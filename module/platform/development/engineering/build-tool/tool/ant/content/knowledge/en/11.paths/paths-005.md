# Converting paths with pathconvert and formatting by operating system in Apache Ant

In Apache Ant, a path can be represented as a data structure consisting of multiple files and directories. This structure is convenient when the build needs a classpath, a library list, or a set of source directories. However, when passing paths to another program, printing them to logs, or writing them into a configuration file, you sometimes need a plain text string with separators appropriate for the target operating system.

The **pathconvert** task takes an Ant path data structure, converts it into a string, and stores it in a property. You can choose formatting for Windows, Unix, or another operating system, specify custom separators between elements, and normalize paths using mapping rules.

## 1. Why do you need to convert paths?

A classpath usually consists of multiple directories and JAR files. Ant's path structure lets you declare elements without manually concatenating strings:

~~~xml
<path id="compile.path">
    <pathelement location="build/classes"/>
    <pathelement location="lib/core.jar"/>
    <pathelement location="lib/logging.jar"/>
</path>
~~~

When a task such as javac takes a path, Ant can use this structure directly:

~~~xml
<javac srcdir="src" destdir="build/classes">
    <classpath refid="compile.path"/>
</javac>
~~~

However, sometimes you need a single string—for instance, to pass to an external program, print to the log, or write into a configuration. A path string is operating-system dependent:

| Component | Windows | Unix/Linux |
|---|---|---|
| Separator between classpath entries | semicolon | colon |
| Directory separator | backslash | forward slash |
| Example classpath | lib\core.jar;lib\logging.jar | lib/core.jar:lib/logging.jar |

These two types of separators serve different roles:

- **Path separator** separates independent entries in a list of paths.
- **Directory separator** separates directory levels within a single path.

Confusing these two separators is a common mistake when building classpaths via manual string concatenation. The pathconvert task lets you control both components independently.

## 2. What does pathconvert do?

The pathconvert task converts an Ant path structure into a string. The data source is typically a path, though compatible path elements such as pathelement, fileset, dirset, or filelist can be used.

The result is usually stored in a property for subsequent tasks to use:

~~~xml
<pathconvert property="compile.classpath.text">
    <path refid="compile.path"/>
</pathconvert>

<echo message="Classpath: ${compile.classpath.text}"/>
~~~

Here:

- compile.path is the previously declared path structure.
- pathconvert iterates over the elements of the path and produces a string representation.
- compile.classpath.text is the property that receives the resulting string.
- echo prints the string for the user to inspect.

pathconvert **converts the representation of path data**. It does not copy files, create directories, or transform one file into another.

### 2.1. Basic syntax

~~~xml
<pathconvert property="property.name">
    <path refid="path.id"/>
</pathconvert>
~~~

You can also declare the path structure directly inside the task:

~~~xml
<pathconvert property="library.list">
    <path>
        <pathelement location="lib/core.jar"/>
        <pathelement location="lib/logging.jar"/>
    </path>
</pathconvert>
~~~

The first form fits when the path is already declared and needs to be reused. The second form is convenient when the path list is only needed for a single conversion.

### 2.2. Important attributes

| Attribute | Meaning |
|---|---|
| property | Name of the property that receives the converted path string. |
| targetos | Target operating system used to select default separator rules. |
| pathsep | Character separating path elements in the resulting string. |
| dirsep | Character separating directory levels within each path. |
| setonempty | Whether to set the property when the path contains no elements. |
| preserveduplicates | Whether to retain duplicate path elements or remove them. |

If no custom rules are specified, Ant uses the default format for the currently running environment. When you need a string formatted for a different operating system, specify targetos or explicitly set pathsep and dirsep.

Ant properties follow the first-definition-wins principle. Therefore, use a new property name for each conversion with a different format.

## 3. Choosing formatting by operating system with targetos

### 3.1. targetos automatically selects both separators

The targetos attribute specifies which operating system the resulting string should be formatted for. Ant selects the separator between elements and the directory separator according to the target operating system.

Example converting a path to Unix format:

~~~xml
<pathconvert
    property="classpath.unix"
    targetos="unix">
    <path refid="compile.path"/>
</pathconvert>
~~~

Converting the same path to Windows format:

~~~xml
<pathconvert
    property="classpath.windows"
    targetos="windows">
    <path refid="compile.path"/>
</pathconvert>
~~~

For the corresponding paths in a project, the output takes an illustrative form like:

~~~text
Unix:
<project-base>/build/classes:<project-base>/lib/core.jar:<project-base>/lib/logging.jar

Windows:
<project-base>\build\classes;<project-base>\lib\core.jar;<project-base>\lib\logging.jar
~~~

The project-base portion represents the actual base directory of the project; the exact resulting paths depend on the build file location and how the path elements are declared.

### 3.2. targetos values

Ant supports common target operating system names such as:

- windows
- unix
- netware
- os/2
- tandem
- openvms
- mac

Legacy formats may still appear in build files shared with specialized environments. In modern projects, the two most common choices are Windows and Unix.

The targetos name is a formatting value recognized by pathconvert. Use the exact names supported by the task; do not substitute arbitrary names such as linux-server or my-os.

### 3.3. targetos does not change the running operating system

Example:

~~~xml
<pathconvert
    property="remote.classpath"
    targetos="unix">
    <path refid="compile.path"/>
</pathconvert>
~~~

This directive tells pathconvert to produce a string following Unix conventions. It does not switch the machine running Ant to Unix, nor does it install or move libraries to a Unix machine.

If the build runs on Windows but generates commands or configurations for a Unix environment, targetos helps format the string appropriately for the consumer. However, whether the files actually exist at those corresponding locations on the target system is a separate concern that the build must ensure.

## 4. Setting pathsep and dirsep manually

targetos is convenient when you want standard rules. In some cases, you may only want to change one separator or format according to a custom convention. In that situation, you can set pathsep and dirsep directly.

### 4.1. pathsep: separator between elements

Example:

~~~xml
<pathconvert
    property="classpath.semicolon"
    pathsep=";">
    <path refid="compile.path"/>
</pathconvert>
~~~

The resulting string uses semicolons between entries, regardless of the default on the running operating system.

Similarly, you can use a colon:

~~~xml
<pathconvert
    property="classpath.colon"
    pathsep=":">
    <path refid="compile.path"/>
</pathconvert>
~~~

Choose the separator according to the format required by the receiving program. For example, a Java classpath uses semicolons on Windows and colons on Unix/Linux.

### 4.2. dirsep: directory-level separator

Example forcing paths to use forward slashes:

~~~xml
<pathconvert
    property="classpath.forward.slash"
    dirsep="/">
    <path refid="compile.path"/>
</pathconvert>
~~~

Or forcing backslashes:

~~~xml
<pathconvert
    property="classpath.back.slash"
    dirsep="\">
    <path refid="compile.path"/>
</pathconvert>
~~~

dirsep only controls the separator inside each path. It does not change the separator between elements in the list.

### 4.3. Combining pathsep and dirsep

You can set both:

~~~xml
<pathconvert
    property="classpath.custom"
    pathsep=";"
    dirsep="/">
    <path refid="compile.path"/>
</pathconvert>
~~~

The resulting string looks like:

~~~text
<path-1>/<folder>/<file.jar>;<path-2>/<folder>/<file.jar>
~~~

This is a custom format: entries are separated by semicolons, while directory levels are separated by forward slashes.

### 4.4. Configuration precedence

You can use targetos to choose a default rule set, then use pathsep or dirsep to override individual components.

Example:

~~~xml
<pathconvert
    property="classpath.unix.semicolon"
    targetos="unix"
    pathsep=";">
    <path refid="compile.path"/>
</pathconvert>
~~~

In this example, directory formatting follows Unix rules, while path elements are separated by semicolons because pathsep is explicitly specified.

This combination is useful when the target format follows a special convention that does not match a single operating system's standard format completely.

## 5. Transforming paths with map

### 5.1. map is used to map path prefixes

Beyond separators, you sometimes need to change a root portion of a path. For example, paths in the build environment may reside under one directory, while the deployment environment uses a different root directory.

The map element lets you declare a mapping from one prefix to another:

~~~xml
<pathconvert property="deployment.classpath" targetos="unix">
    <path refid="compile.path"/>
    <map
        from="/workspace/inventory/lib"
        to="/opt/inventory/lib"/>
</pathconvert>
~~~

If a path element starts with the from prefix, pathconvert replaces that prefix with the to value when generating the result.

Illustrative example:

~~~text
Input path:
/workspace/inventory/lib/core.jar

Mapping:
from = /workspace/inventory/lib
to   = /opt/inventory/lib

Mapped path:
/opt/inventory/lib/core.jar
~~~

map is suitable when you need to translate a known path root, such as from a workspace directory to an installation directory on the target environment.

### 5.2. Mapping multiple prefixes

You can declare multiple map elements inside a single pathconvert:

~~~xml
<pathconvert property="deployment.classpath" targetos="unix">
    <path refid="compile.path"/>

    <map from="/workspace/inventory/lib"
         to="/opt/inventory/lib"/>

    <map from="/workspace/inventory/classes"
         to="/opt/inventory/classes"/>
</pathconvert>
~~~

Each map describes a source-and-target prefix pair. This is useful when libraries and compiled classes reside in different directories in the deployment environment.

Declare specific, readable mappings and avoid overlapping prefixes that behave unpredictably. When a path does not match any map, that path is converted using the general formatting rules.

### 5.3. map does not move files

map only alters the generated path string. It does not create target directories, copy JARs, or verify that target files exist.

If you need to deploy libraries, use file manipulation tasks such as copy or appropriate deployment tasks. pathconvert only helps produce the path representation expected by the next step.

## 6. setonempty and preserveduplicates

These two attributes control how pathconvert handles special input lists.

### 6.1. setonempty

If the path has no elements, setonempty decides whether to create the result property.

Example:

~~~xml
<path id="optional.path"/>

<pathconvert
    property="optional.classpath"
    setonempty="false">
    <path refid="optional.path"/>
</pathconvert>
~~~

With setonempty="false", pathconvert does not set the optional.classpath property when the input list is empty. This is useful when the absence of paths is meaningful and downstream tasks need to distinguish an unset property from a property containing an empty string.

If you want the property to be set even when the result is empty, use setonempty="true".

Note that an existing Ant property is not unset simply because pathconvert does not assign a new value. Because of the first-definition-wins rule, use a distinct property name if you need explicit state control.

### 6.2. preserveduplicates

A path may contain the same element multiple times, for instance because two library groups both include a JAR. The preserveduplicates attribute controls whether repeated elements are kept in the resulting string.

~~~xml
<path id="repeated.path">
    <pathelement location="lib/core.jar"/>
    <pathelement location="lib/logging.jar"/>
    <pathelement location="lib/core.jar"/>
</path>

<pathconvert
    property="classpath.unique"
    preserveduplicates="false">
    <path refid="repeated.path"/>
</pathconvert>
~~~

With preserveduplicates="false", duplicate entries are removed from the converted result.

If you want to preserve the original order and occurrences of every element, use preserveduplicates="true".

Do not deduplicate mechanically. Some tools have specific classpath handling rules; before removing repeated entries, determine whether ordering and repetition carry meaning for the receiving program.

## 7. Example: generating classpaths for Windows and Unix

Suppose a project has the following structure:

~~~text
inventory-app/
├── build.xml
├── src/
├── build/
│   └── classes/
└── lib/
    ├── core.jar
    └── logging.jar
~~~

Declare a shared path:

~~~xml
<path id="compile.path">
    <pathelement location="build/classes"/>
    <pathelement location="lib/core.jar"/>
    <pathelement location="lib/logging.jar"/>
</path>
~~~

Convert to Unix format:

~~~xml
<pathconvert
    property="classpath.unix"
    targetos="unix">
    <path refid="compile.path"/>
</pathconvert>
~~~

Convert to Windows format:

~~~xml
<pathconvert
    property="classpath.windows"
    targetos="windows">
    <path refid="compile.path"/>
</pathconvert>
~~~

Use the two properties:

~~~xml
<target name="show-classpaths">
    <echo message="Unix classpath: ${classpath.unix}"/>
    <echo message="Windows classpath: ${classpath.windows}"/>
</target>
~~~

If you need to forward the string to an external tool, pass the appropriate property to that task's attribute. The example uses echo just to display the strings; in an actual build, pass the property to the task expecting that path format.

### 7.1. Generating both strings in a single build

You can declare two pathconvert invocations from the same path:

~~~xml
<pathconvert property="classpath.unix" targetos="unix">
    <path refid="compile.path"/>
</pathconvert>

<pathconvert property="classpath.windows" targetos="windows">
    <path refid="compile.path"/>
</pathconvert>
~~~

Both conversions share the same data structure while saving their results into two different properties. This is helpful when a build generates scripts or configuration files for multiple platforms.

### 7.2. Using a custom format

If the target tool requires a custom separator, you can set it directly:

~~~xml
<pathconvert
    property="classpath.custom"
    pathsep="|"
    dirsep="/">
    <path refid="compile.path"/>
</pathconvert>
~~~

The resulting string looks like:

~~~text
<path-1>/<folder>/<file.jar>|<path-2>/<folder>/<file.jar>
~~~

The | character here is only an illustrative example. Only use this separator if the receiving program understands it according to that exact convention.

## 8. Combining pathconvert with properties and targets

pathconvert is often placed at the project level if its result is needed across multiple targets. If only one target needs the converted string, you can place the task inside that target.

### 8.1. Converting once and reusing

~~~xml
<project name="inventory-app" default="show-classpath" basedir=".">

    <path id="compile.path">
        <pathelement location="build/classes"/>
        <pathelement location="lib/core.jar"/>
        <pathelement location="lib/logging.jar"/>
    </path>

    <pathconvert
        property="compile.classpath.text"
        targetos="unix">
        <path refid="compile.path"/>
    </pathconvert>

    <target name="show-classpath">
        <echo message="${compile.classpath.text}"/>
    </target>

    <target name="package">
        <echo message="Using path: ${compile.classpath.text}"/>
    </target>

</project>
~~~

When Ant loads the project, project-level path and pathconvert elements are processed to create the property. Targets can then use that property.

### 8.2. Converting inside a target

If the string is only needed for a single step, put pathconvert inside the target:

~~~xml
<target name="prepare-external-command">
    <pathconvert
        property="external.classpath"
        targetos="windows">
        <path refid="compile.path"/>
    </pathconvert>

    <echo message="External classpath: ${external.classpath}"/>
</target>
~~~

This keeps the conversion close to where it is used. However, Ant properties remain immutable: if the property was already set earlier, a subsequent conversion cannot overwrite the old value in the normal way. Choose property names suited to each configuration.

## 9. Handling paths with spaces and special characters

A path may contain spaces:

~~~text
C:\Program Files\Inventory\lib\core.jar
~~~

pathconvert generates the path string, but **does not automatically quote individual elements** according to the syntax of a shell or receiving program.

If the resulting string is passed to a command line, quoting must be handled according to the rules of the shell or executing task. Double quotes around the entire classpath are not always equivalent to quoting individual entries; that depends on the receiving program's syntax.

For example, a Windows classpath containing two paths with spaces:

~~~text
C:\Program Files\Inventory\lib\core.jar;C:\Shared Libraries\logging.jar
~~~

The semicolon separates the two classpath elements. If you concatenate manually and misplace quotes, the program may treat the entire string as a single path or split arguments incorrectly.

Let tasks that accept classpaths handle path structures directly whenever possible. Only convert to a string when an external program interface or configuration file genuinely requires a string.

## 10. Limitations to understand

### 10.1. pathconvert does not verify target files on another machine

Choosing targetos="unix" does not prove that the corresponding paths exist on a Unix machine. The task formats a string according to formatting rules; the build must still ensure that libraries and directories are present in the target environment.

### 10.2. Converting separators does not mean mapping path roots

Changing dirsep from backslash to forward slash only adjusts the directory separator character. If a path starts with a Windows drive letter while the target environment uses a different Unix directory tree, you need map or an appropriate target path configuration.

### 10.3. Path separator differs from directory separator

Example:

~~~text
lib/core.jar;lib/logging.jar
~~~

The semicolon separates two path elements on Windows. Backslashes or forward slashes separate directories inside each element.

If you mistakenly set pathsep to a slash, the library list can turn into a string that can no longer be split into entries.

### 10.4. Result properties do not update automatically

If the target property is already set, a subsequent pathconvert does not replace the old value under standard property behavior. Use distinct property names for outputs such as classpath.unix and classpath.windows.

## 11. Common misconceptions

### 11.1. Thinking pathconvert only flips slashes

The task also joins path elements into one string, selects the path separator, handles duplicate elements, and can map path prefixes.

### 11.2. Using pathsep instead of dirsep

pathsep separates independent elements. dirsep separates directory levels within one element. The two attributes are not interchangeable.

### 11.3. Thinking targetos changes the machine running Ant

targetos only selects the output string formatting. It does not change the operating system, move files, or switch execution environments.

### 11.4. Thinking map copies directories

map only maps prefixes in the path string. To copy files, you need a task such as copy.

### 11.5. Thinking pathconvert checks whether libraries exist

pathconvert converts the provided path structure. If you need to verify file existence, use an appropriate condition or task such as available before using the path.

### 11.6. Concatenating classpaths as strings manually

Manually joining with colons or semicolons easily produces incorrect output when running on another platform. Declare paths using Ant elements and use pathconvert when a string is truly needed.

## 12. Process for choosing pathconvert configuration

When converting a path to a string, decide in order:

1. Identify the input path structure and the elements to include in the result.
2. Identify the operating system that the receiving program will use.
3. Choose targetos if you want to use that operating system's standard separator set.
4. Set pathsep or dirsep explicitly if the program interface requires a different convention.
5. Use map when you need to change a root directory prefix.
6. Decide whether to keep duplicate elements using preserveduplicates.
7. Decide whether to set the property when the path is empty using setonempty.
8. Save the result into a dedicated property and pass it to the appropriate receiving task or program.

## 13. Key takeaways

- **pathconvert** converts an Ant path structure into a text string.
- **targetos** selects formatting for a target operating system, usually Windows or Unix.
- **pathsep** separates elements in a path list.
- **dirsep** separates directory levels within each path.
- **map** replaces one path prefix with another in the resulting string.
- **setonempty** controls whether the property is set when the input is empty.
- **preserveduplicates** controls whether repeated elements are kept or removed.
- pathconvert only formats paths; it does not copy files, deploy libraries, or verify that the target machine has those paths.
- Whenever possible, keep the path structure for Ant tasks to use directly; convert to a string only when an external interface requires it.

When you properly distinguish between the path separator and directory separator, and know how to use targetos, pathsep, dirsep, and map, you can produce consistent classpath strings or path lists for multiple operating systems without manually concatenating strings per platform.
