# Reading and Writing Configuration with `loadproperties`, `loadfile`, and `propertyfile` in Apache Ant

Apache Ant provides tasks for working with configuration data outside the buildfile. Three commonly encountered tasks are **loadproperties**, **loadfile**, and **propertyfile**. They have similar-sounding names but handle three different processing directions:

- **loadproperties** reads a file in Java Properties format and loads each key/value pair into Ant's property system.
- **loadfile** reads the entire content of a file into a single property.
- **propertyfile** creates or updates entries in a properties file to persist configuration long-term.

Understanding the exact role of each task helps separate buildfile logic from configuration, read required text content, and update values such as build numbers or release timestamps.

## 1. Distinguishing the three tasks

| Task | Data direction | Result | Appropriate scenario |
|---|---|---|---|
| loadproperties | Properties file → Ant | Multiple properties in the project | Loading environment configs, versions, directories, endpoints. |
| loadfile | Text file → Ant | One property containing the entire file content | Reading banners, release notes, or template content. |
| propertyfile | Ant → Properties file | File created or updated | Incrementing build numbers, writing versions, updating run timestamps. |

For example, a configuration file:

~~~properties
app.name=Inventory Service
app.version=2.4.0
app.environment=staging
~~~

If you want to use individual values in the buildfile, use **loadproperties**. If you have a `release-notes.txt` file containing multiple lines of text and want to put the entire content into one property, use **loadfile**. If you want to write a new `build.number` to a file so subsequent runs can continue using it, use **propertyfile**.

An important point: properties in Ant follow the **first definition wins** principle. File-reading tasks do not turn properties into reassignable variables. File-writing tasks also do not imply updating properties already loaded in the project's memory.

## 2. Reading properties files with `loadproperties`

### 2.1. Purpose and how it works

The `loadproperties` task reads a file in Java Properties format. Each key in the file becomes a property name, and its corresponding value becomes the property value.

Example `config/build.properties` file:

~~~properties
app.name=Inventory Service
app.version=2.4.0
app.environment=staging
build.number=15
~~~

Load the file:

~~~xml
<loadproperties srcFile="config/build.properties"/>
~~~

After the task runs, the buildfile can reference:

~~~xml
<echo message="Application: ${app.name}"/>
<echo message="Version: ${app.version}"/>
<echo message="Environment: ${app.environment}"/>
<echo message="Build: ${build.number}"/>
~~~

Thus, `loadproperties` turns multiple configuration lines into multiple separate properties. You can use them in task attributes, target conditions, paths, or log messages.

### 2.2. Syntax and commonly used attributes

~~~xml
<loadproperties srcFile="path/to/config.properties"/>
~~~

| Attribute | Meaning |
|---|---|
| srcFile | Properties file to read. |
| resource | Resource name to load from the classpath. Can be used instead of `srcFile`. |
| classpath | Classpath to search for the resource. |
| classpathref | Reference to a path declared with an `id` to search for the resource. |
| prefix | Prefix prepended to the names of loaded properties. |
| prefixValues | If enabled, prepends the same prefix to property names in `${...}` references inside loaded values. |
| encoding | Character encoding used to read the file. |
| failonerror | Determines whether failing to read the source causes the build to fail. |

Typically, you choose one source to read: `srcFile` for a file on the filesystem or `resource` for a resource locatable via the classpath.

### 2.3. Loading a file with a `prefix`

When multiple configuration files may contain colliding key names, use `prefix` to distinguish property groups.

Example file:

~~~properties
name=Inventory Service
version=2.4.0
environment=staging
~~~

Load with a prefix:

~~~xml
<loadproperties
    srcFile="config/simple.properties"
    prefix="app"/>
~~~

The created properties are named:

~~~text
app.name
app.version
app.environment
~~~

When using them:

~~~xml
<echo message="Application: ${app.name}"/>
<echo message="Version: ${app.version}"/>
~~~

`prefix` only changes property names upon loading. It does not alter the source file's content.

This approach is useful when one buildfile needs to load multiple configuration groups:

~~~xml
<loadproperties srcFile="config/app.properties" prefix="app"/>
<loadproperties srcFile="config/database.properties" prefix="db"/>
<loadproperties srcFile="config/deployment.properties" prefix="deploy"/>
~~~

All three files can contain the `name` key, yet they are distinguished as `app.name`, `db.name`, and `deploy.name`.

### 2.4. Understanding `prefixValues`

Suppose `config/message.properties` contains:

~~~properties
name=Inventory Service
welcome=Welcome to ${name}
~~~

If loaded with:

~~~xml
<loadproperties
    srcFile="config/message.properties"
    prefix="app"/>
~~~

then the property names become `app.name` and `app.welcome`. However, the `${name}` reference inside the `welcome` value keeps the name `name`.

When you want references inside values to also receive the prefix, use `prefixValues="true"`:

~~~xml
<loadproperties
    srcFile="config/message.properties"
    prefix="app"
    prefixValues="true"/>
~~~

The loaded values are effectively equivalent to:

~~~text
app.name = Inventory Service
app.welcome = Welcome to ${app.name}
~~~

Then, when Ant expands property references in a task that uses `app.welcome`, the reference will point to `app.name`.

Distinguish between the two behaviors:

- `prefix` renames the loaded properties.
- `prefixValues` adjusts referenced property names inside the loaded values.

`prefixValues` is not an option to immediately expand every expression; it adjusts names within property references.

### 2.5. Loading a resource from the classpath

Not every configuration resides as a file with a direct path. If a properties file is packaged on the classpath, you can use the `resource` attribute.

Example:

~~~xml
<path id="build.config.classpath">
    <pathelement location="config-resources"/>
    <pathelement location="lib/build-support.jar"/>
</path>

<loadproperties
    resource="defaults.properties"
    classpathref="build.config.classpath"
    prefix="defaults"/>
~~~

Ant locates the `defaults.properties` resource through the specified classpath and loads the properties with the `defaults` prefix.

You can declare the classpath inline if reuse is not needed:

~~~xml
<loadproperties resource="defaults.properties">
    <classpath>
        <pathelement location="config-resources"/>
    </classpath>
</loadproperties>
~~~

`resource` is suitable for configuration distributed alongside build resources or support libraries. `srcFile` is suitable when you want to specify explicitly where the configuration file resides on the filesystem.

### 2.6. Properties file format

Properties files usually have key-and-value pairs:

~~~properties
app.name=Inventory Service
app.version=2.4.0
app.environment=staging
~~~

Either an equals sign or a colon can separate keys and values:

~~~properties
app.name=Inventory Service
app.version:2.4.0
~~~

Lines starting with `#` or `!` are typically treated as comments:

~~~properties
# Application configuration
app.name=Inventory Service
! Release version
app.version=2.4.0
~~~

Leading whitespace is handled according to Java Properties format rules. If a value needs to contain special characters, delimiters, or line breaks, use the format's escaping rules.

Example:

~~~properties
message=Hello\=Ant
windows.path=C\:\\tools\\ant
multiline=First line\
  second line
~~~

Some notes:

- Equals signs or colons in values may require escaping depending on position.
- Backslashes have special meaning in properties files.
- A trailing backslash at the end of a line can join the next line into the same value.
- Unicode characters can be represented using `\uXXXX` escapes in Java Properties format.

If configuration contains Vietnamese or non-ASCII characters, align the encoding between the tool creating the file and the task reading it. You can specify `encoding` on `loadproperties` when your Ant version supports this attribute. Traditional Java properties format uses ISO-8859-1 with Unicode escapes; when choosing another encoding, ensure the file is written and read with the same convention.

### 2.7. Conditional loading when a configuration file is optional

In some projects, a local configuration file may not exist on every machine. When the task supports `failonerror`, you can allow ignoring read errors for optional sources:

~~~xml
<loadproperties
    srcFile="config/local.properties"
    prefix="local"
    failonerror="false"/>
~~~

This usage is only appropriate when the file is genuinely optional. If the file holds configuration required for a correct build, let file-reading errors fail the build to avoid running with missing or inaccurate configuration.

## 3. Reading entire file contents with `loadfile`

### 3.1. Purpose and how it works

`loadfile` reads the entire content of a text file and stores it in **a single property**. This task does not parse contents into key/value pairs like `loadproperties`.

Example `release-notes.txt` file:

~~~text
Version 2.4.0

- Add inventory search.
- Improve report export.
- Fix startup configuration.
~~~

Load the content:

~~~xml
<loadfile
    property="release.notes"
    srcFile="release-notes.txt"
    encoding="UTF-8"/>
~~~

Then you can use the property in another task:

~~~xml
<echo message="${release.notes}"/>
~~~

The `release.notes` property holds the entire file content, including the lines and newline characters read.

### 3.2. Syntax and commonly used attributes

~~~xml
<loadfile
    property="property.name"
    srcFile="path/to/file.txt"
    encoding="UTF-8"/>
~~~

| Attribute | Meaning |
|---|---|
| property | Name of the property receiving the entire file content. |
| srcFile | Text file to read. |
| encoding | Character encoding used to decode the file content. |
| failonerror | Determines whether failing to read the file causes the build to fail. |

`property` and `srcFile` are the two core pieces of information: Ant needs to know which file the content comes from and which property it will be placed into.

### 3.3. Using `loadfile` to pass content into tasks

Example sending a banner to the log:

~~~xml
<loadfile
    property="build.banner"
    srcFile="config/banner.txt"
    encoding="UTF-8"/>

<target name="show-banner">
    <echo message="${build.banner}"/>
</target>
~~~

Example writing release notes to another file:

~~~xml
<loadfile
    property="release.notes"
    srcFile="release-notes.txt"
    encoding="UTF-8"/>

<target name="publish-notes">
    <echo file="build/release-notes.txt"
          message="${release.notes}"/>
</target>
~~~

In the second example, `loadfile` only reads the content and creates the property. The `echo` task is what writes the content to the destination file.

### 3.4. Transforming content with `filterchain`

`loadfile` can be combined with `filterchain` to transform content while reading. This is useful when a file contains comment lines, trailing whitespace, or needs certain filters applied before storing into a property.

Example `config/banner.txt` file:

~~~text
# Banner shown during build
Inventory Service
Release channel: staging
# Internal note: this line is not shown
~~~

Load the file and strip comment lines starting with `#`:

~~~xml
<loadfile
    property="build.banner"
    srcFile="config/banner.txt"
    encoding="UTF-8">

    <filterchain>
        <striplinecomments>
            <comment value="#"/>
        </striplinecomments>
    </filterchain>

</loadfile>
~~~

After the `filterchain`, the property contains the filtered content. `striplinecomments` is a filter reader that removes comment lines matching the marker declared in the `comment` element.

Multiple filter readers can be chained in order:

~~~xml
<loadfile
    property="release.notes"
    srcFile="release-notes.txt"
    encoding="UTF-8">

    <filterchain>
        <striplinecomments>
            <comment value="#"/>
        </striplinecomments>
        <trim/>
    </filterchain>

</loadfile>
~~~

Filter reader order matters because the output of an earlier filter becomes the input to the next filter. Only add filters when you actually want to alter the content being read; if you need to keep the file unchanged, load it directly.

### 3.5. `loadfile` is not for reading a properties file into multiple properties

Suppose a file contains:

~~~properties
app.name=Inventory Service
app.version=2.4.0
~~~

If you use:

~~~xml
<loadfile
    property="config.text"
    srcFile="config/build.properties"
    encoding="UTF-8"/>
~~~

Ant creates a single property named `config.text`, containing the raw two-line content. Ant does not automatically create `app.name` and `app.version`.

To get individual properties, use `loadproperties`:

~~~xml
<loadproperties srcFile="config/build.properties"/>
~~~

This is the most important difference between the two file-reading tasks.

### 3.6. Content size and usage

Because the entire file is held in a single property, `loadfile` is suited for reasonably sized text content such as banners, release notes, message templates, or a configuration snippet that needs to be forwarded.

Do not use `loadfile` by default for binary files or very large files. A property is string data in build memory; this task is not a mechanism for transferring binary files or streaming large data volumes.

If the content is output to logs or error messages, validate the data before printing. Files may contain tokens, passwords, or internal information you do not want appearing in build logs.

## 4. Writing and updating properties files with `propertyfile`

### 4.1. Purpose and how it works

`propertyfile` creates or updates a file in Java Properties format. Unlike `loadproperties` and `loadfile`, this task writes data from the build to a file to persist it for future runs.

Example initial `build.properties` file:

~~~properties
app.version=2.4.0
build.number=15
~~~

Buildfile:

~~~xml
<propertyfile file="build.properties">
    <entry key="build.number"
           type="int"
           operation="+"
           value="1"/>
</propertyfile>
~~~

After the task runs, `build.number` is incremented by one. The next run can read the file again to obtain the new value.

`propertyfile` is well suited for data that needs to persist across runs, such as:

- Incrementing build numbers.
- Release versions or identifiers.
- Last build timestamp.
- State values managed by the build process.

### 4.2. Syntax and commonly used attributes

~~~xml
<propertyfile file="path/to/build.properties">
    <entry key="property.name" value="new-value"/>
</propertyfile>
~~~

Commonly used task attributes:

| Attribute | Meaning |
|---|---|
| file | Properties file to create or update. |
| comment | Header comment written to the file. |
| encoding | Character encoding used when writing the file, if your Ant version supports this attribute. |

Each child `entry` element describes one property to update. The task can process multiple entries in a single run.

### 4.3. Updating string values

For string values, declare `key` and `value`:

~~~xml
<propertyfile file="config/build.properties"
              comment="Generated by Apache Ant">
    <entry key="app.version" value="2.5.0"/>
    <entry key="app.environment" value="production"/>
    <entry key="release.channel" value="stable"/>
</propertyfile>
~~~

If a key already exists, its value is updated. If the key does not exist yet, the task adds the new key to the file.

If the file does not exist yet, `propertyfile` can create a new file and write the declared entries.

### 4.4. Incrementing build numbers with `type="int"`

An application often needs an incrementing build number after each execution of the release process.

Example:

~~~properties
build.number=15
~~~

Ant configuration:

~~~xml
<propertyfile file="build.properties">
    <entry key="build.number"
           type="int"
           operation="+"
           value="1"
           default="0"/>
</propertyfile>
~~~

Result after the first run with an initial value of 15:

~~~properties
build.number=16
~~~

Attributes inside `entry`:

- `key`: name of the property to update.
- `type="int"`: treats the value as an integer.
- `operation="+"`: adds the new value to the current value.
- `value="1"`: amount to add.
- `default="0"`: starting value if the key is not yet in the file.

Commonly used arithmetic operations include:

| operation | Meaning |
|---|---|
| = | Assign value. |
| + | Add. |
| - | Subtract. |
| * | Multiply. |
| / | Divide. |
| % | Modulo (remainder). |

Arithmetic operations require the current value to be parseable as a valid number. If the file contains a non-numeric string for an `int`-typed entry, the task may fail when processing that value.

Example incrementing a build number:

~~~xml
<entry key="build.number"
       type="int"
       operation="+"
       value="1"
       default="0"/>
~~~

Example decrementing a counter:

~~~xml
<entry key="retry.remaining"
       type="int"
       operation="-"
       value="1"
       default="3"/>
~~~

Choose a `default` value suited to the business meaning. If no default is declared, the fallback depends on the entry type and the task's rules.

### 4.5. Writing timestamps with `type="date"`

You can record the update timestamp using a `date`-typed entry:

~~~xml
<propertyfile file="build.properties">
    <entry key="last.build"
           type="date"
           value="now"
           pattern="yyyy-MM-dd HH:mm:ss"/>
</propertyfile>
~~~

`value="now"` instructs the task to capture the current timestamp. `pattern` defines the date-time string format according to Java date format rules.

Example written value:

~~~properties
last.build=2026-11-12 22:30:00
~~~

The exact value depends on the execution time and the build environment's timezone.

Some formatting patterns:

| Pattern | Illustrative output format |
|---|---|
| yyyy-MM-dd | 2026-11-12 |
| yyyyMMdd | 20261112 |
| yyyy-MM-dd HH:mm:ss | 2026-11-12 22:30:00 |
| dd/MM/yyyy | 12/11/2026 |

Uppercase and lowercase characters in patterns have different meanings. For example, `MM` is month, whereas `mm` is minute.

### 4.6. Multiple entries in a single write

You can update multiple values at once:

~~~xml
<propertyfile file="config/build.properties"
              comment="Build metadata">
    <entry key="app.version" value="2.5.0"/>
    <entry key="build.number"
           type="int"
           operation="+"
           value="1"
           default="0"/>
    <entry key="last.build"
           type="date"
           value="now"
           pattern="yyyy-MM-dd HH:mm:ss"/>
</propertyfile>
~~~

This lets a single task write build metadata atomically together. Each entry has its own type and rules.

### 4.7. Comments and file formatting

The `comment` attribute sets the header comment for the written file. Do not treat `propertyfile` as a text editor that preserves every original line, order, whitespace, and comment intact. The task reads the properties and rewrites the file using properties persistence mechanics; old layout and comments may not be preserved verbatim.

If a configuration file has human-authored comments, special ordering, or formatting that must be preserved strictly, consider using an appropriate text-processing tool instead of using `propertyfile` to edit that file.

## 5. In-memory properties vs. values written to a file

This is essential to understand when combining the three tasks.

### 5.1. `loadproperties` and `loadfile` set properties on the project

Both file-reading tasks load data into Ant's property system:

~~~xml
<loadproperties srcFile="build.properties"/>
<loadfile property="release.notes" srcFile="release-notes.txt"/>
~~~

Already-set properties follow Ant's standard immutability rules. If a property with the same name already exists, file-reading tasks should not be treated as a way to overwrite the old value.

### 5.2. `propertyfile` updates a file, not a standard property assignment

The `propertyfile` task persists values to a file. It is not a mechanism for reassigning a property already loaded in the project.

For example, if the buildfile already loaded:

~~~xml
<loadproperties srcFile="build.properties"/>
~~~

and then updates the file:

~~~xml
<propertyfile file="build.properties">
    <entry key="build.number"
           type="int"
           operation="+"
           value="1"/>
</propertyfile>
~~~

then the file on disk has the new build number. The `build.number` property loaded earlier in the project still retains its old value for the current run.

If you need to read back the newly written value, load the file into a new namespace using a prefix:

~~~xml
<loadproperties
    srcFile="build.properties"
    prefix="stored"/>
~~~

Then use `${stored.build.number}` to read the newly persisted value.

Do not expect reloading into the same property name to overwrite the old value, because the first-definition-wins rule still applies.

### 5.3. Choosing the right task by data direction

~~~text
                   Properties file
                  /               \
                 /                 \
        loadproperties             propertyfile
              |                         ^
              v                         |
      Multiple Ant properties      Update file
                                       
        Text file
            |
            v
         loadfile
            |
            v
    One property with content
~~~

- Data flows from a properties file into multiple properties: `loadproperties`.
- Data flows from a text file into one property: `loadfile`.
- Data from the build is written back to a properties file: `propertyfile`.

## 6. Combining the three tasks in a workflow

A build can load application configuration, read release notes, and update metadata for the run.

### 6.1. Input file structure

Suppose you have these files:

~~~text
project/
├── build.xml
└── config/
    ├── build.properties
    └── release-notes.txt
~~~

`config/build.properties`:

~~~properties
name=Inventory Service
version=2.4.0
environment=staging
build.number=15
~~~

`config/release-notes.txt`:

~~~text
# Release notes
Inventory Service 2.4.0

- Add inventory search.
- Improve report export.
~~~

### 6.2. Buildfile combining the tasks

~~~xml
<project name="inventory-service" default="show-config" basedir=".">

    <property name="config.dir" location="config"/>

    <!-- Load each configuration entry as a property with prefix app. -->
    <loadproperties
        srcFile="config/build.properties"
        prefix="app"
        prefixValues="true"
        encoding="UTF-8"/>

    <!-- Read all release notes, stripping comment lines. -->
    <loadfile
        property="release.notes"
        srcFile="config/release-notes.txt"
        encoding="UTF-8">
        <filterchain>
            <striplinecomments>
                <comment value="#"/>
            </striplinecomments>
        </filterchain>
    </loadfile>

    <target name="show-config">
        <echo message="Application: ${app.name}"/>
        <echo message="Version: ${app.version}"/>
        <echo message="Environment: ${app.environment}"/>
        <echo message="Release notes: ${release.notes}"/>
    </target>

    <target name="update-build-metadata">
        <propertyfile
            file="config/build.properties"
            comment="Updated by Apache Ant">
            <entry key="build.number"
                   type="int"
                   operation="+"
                   value="1"
                   default="0"/>
            <entry key="last.build"
                   type="date"
                   value="now"
                   pattern="yyyy-MM-dd HH:mm:ss"/>
        </propertyfile>

        <!-- Reload into a separate namespace to read the new value. -->
        <loadproperties
            srcFile="config/build.properties"
            prefix="stored"
            encoding="UTF-8"/>

        <echo message="New build number: ${stored.build.number}"/>
    </target>

</project>
~~~

### 6.3. Tracing data step by step

When running:

~~~bash
ant show-config
~~~

Ant loads the `app.*` properties, reads the entire release notes into `release.notes`, and then the `show-config` target uses those values.

When running:

~~~bash
ant update-build-metadata
~~~

Ant executes the target that updates the file. If `build.number` was initially 15, the file is updated to 16; at the same time, `last.build` receives the current timestamp. The `loadproperties` task inside the target loads the newly written values into the `stored.*` namespace, allowing the target to print the new build number.

Data flow:

~~~text
build.properties
      |
      | loadproperties (prefix=app)
      v
  app.name, app.version, app.environment
      |
      +------> show-config

release-notes.txt
      |
      | loadfile
      v
  release.notes
      |
      +------> show-config

build.properties
      |
      | propertyfile
      v
  Updates build.number and last.build
      |
      | loadproperties (prefix=stored)
      v
  stored.build.number, stored.last.build
~~~

In real workflows, consider when configuration is loaded versus when the file is updated. If `app.*` is loaded at the project level before running the metadata-update target, those properties remain a snapshot from load time. If a target needs the new values, reload them into a separate namespace after writing the file.

## 7. Error handling and encoding

### 7.1. Required files and optional files

If a file is a mandatory input, let the task fail when it cannot read the file. A build missing critical configuration might produce wrong artifacts or fall back to unintended default values.

If a file is optional, you can use `failonerror="false"` on tasks supporting this attribute:

~~~xml
<loadproperties
    srcFile="config/local.properties"
    prefix="local"
    failonerror="false"/>
~~~

When ignoring errors, ensure default values or alternative logic are in place so the build still operates properly if the file does not exist. Do not turn errors reading required configuration into warnings and continue silently.

### 7.2. Choosing an explicit encoding

For text files containing Vietnamese or other non-ASCII characters, standardize on UTF-8 between the file creator and file reader:

~~~xml
<loadfile
    property="release.notes"
    srcFile="release-notes.txt"
    encoding="UTF-8"/>
~~~

For properties files, pay attention to Java Properties encoding rules and the Ant version. The traditional format uses ISO-8859-1 with Unicode escapes; if you select another encoding via an attribute supported by the task, ensure the file is written and read with the same encoding.

When using `propertyfile`, determine an output encoding compatible with the tools that will read the file in subsequent runs. A file written with an encoding different from how a task reads it can lead to corrupted Vietnamese characters.

### 7.3. Values containing multi-line content

`loadfile` can put multi-line content into a single property. When forwarding this value to another task, understand how the target task handles newline characters. For example, `echo` can print multi-line content to the log or write it to a file.

For large contents or binary data, use tasks that operate directly on files instead of loading the entire content into a property.

## 8. Common misconceptions

### 8.1. Using `loadfile` to read individual properties keys

`loadfile` creates one property containing the entire raw file content. To turn each key into its own property, use `loadproperties`.

### 8.2. Using `loadproperties` to read arbitrary text files

`loadproperties` expects Java Properties format. A Markdown file, release notes, or HTML is not a valid properties file for this purpose. Use `loadfile` when you need monolithic text content.

### 8.3. Thinking `propertyfile` only changes properties in memory

`propertyfile` updates a file on the filesystem. It is not a reassignment of properties in the project. If you need to use the newly written value, reload it under a new property name.

### 8.4. Thinking `loadproperties` can overwrite old properties

Ant properties follow first-definition-wins. Reloading under the same name is not a reliable way to replace a value that has already been set.

### 8.5. Confusing `prefix` with `prefixValues`

`prefix` renames the loaded properties. `prefixValues` adjusts property reference names inside values. These two attributes solve two different problems.

### 8.6. Thinking `propertyfile` preserves the file verbatim

`propertyfile` reads and rewrites data in properties format. Comments, ordering, and original formatting may change. If you need to preserve human-authored formatting, choose an appropriate text-editing tool.

### 8.7. Ignoring encoding

A UTF-8 file read with a different encoding can corrupt Vietnamese characters. For text and configuration files, standardize the encoding and declare it explicitly when supported by the task.

## 9. How to choose the right task

| Need | Task to use | Result |
|---|---|---|
| Read `app.version`, `app.name`, `db.url` from a config file. | `loadproperties` | Multiple separate properties in Ant. |
| Put entire release notes into one property. | `loadfile` | One property containing multi-line text. |
| Increment `build.number` in a file after each build. | `propertyfile` | Updated properties file. |
| Read a properties resource located on the classpath. | `loadproperties` with `resource` | Multiple properties loaded from the resource. |
| Filter out comment lines when reading text. | `loadfile` with `filterchain` | One property containing filtered content. |
| Update the last build timestamp. | `propertyfile` with a `date`-typed entry | A date-time value persisted in the file. |

A configuration workflow often has three stages:

1. Load input values using `loadproperties` and `loadfile`.
2. Use the properties in build targets and tasks.
3. Persist metadata needed across runs using `propertyfile`.

Not every build needs all three tasks. Choose tasks based on the data structure and the data direction to handle.

## 10. Key takeaways

- **loadproperties** reads a Java Properties file and creates multiple separate properties in Ant.
- **loadfile** reads an entire text file into a single property; it does not parse lines into key/value pairs.
- **propertyfile** creates or updates a properties file to persist values long-term.
- **prefix** prepends a prefix to property names; **prefixValues** adjusts property references inside values.
- **filterchain** allows transforming content while reading in tasks that support it.
- Already-set properties are not overwritten by standard means; writing a file with `propertyfile` does not automatically update old properties in memory.
- Declare encoding explicitly and consistently, especially when files contain Vietnamese characters.
- Choose `loadproperties` for key/value configuration, `loadfile` for monolithic text content, and `propertyfile` for updating on-disk configuration.

Once you understand the data direction and scope of effect of each task, you can organize Ant configuration into manageable files, read data predictably, and persist metadata across builds.
