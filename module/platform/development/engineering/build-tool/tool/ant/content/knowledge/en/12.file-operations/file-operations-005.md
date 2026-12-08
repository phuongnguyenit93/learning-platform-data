# Concatenating Content with `concat` and Updating Timestamps with `touch`

In Apache Ant, many build workflows need to concatenate text files into a single output file: combining documentation sections, merging configuration fragments, generating source lists, or aggregating reports. After creating files, the build may also need to update the timestamp (last modified time) of a file or group of files so other tools recognize when data was created or updated.

Ant provides two tasks for these two jobs:

- **concat** reads content from one or more resources in order and writes them sequentially to the output.
- **touch** creates a file if it does not exist yet or updates the last modified time of an existing file.

Concat operates on **content**. Touch operates on filesystem **time metadata**. Understanding this difference helps you choose the right task when producing artifacts and orchestrating build steps.

## 1. Concatenating Multiple Files with `concat`

The **concat** task accepts nested resource collections and concatenates their contents in order. The result is usually written to a destination file via the **destfile** attribute.

Basic example:

~~~xml
<concat destfile="build/all-notes.txt">
    <filelist dir="docs/parts"
              files="01-intro.txt,02-setup.txt,03-usage.txt"/>
</concat>
~~~

Ant reads the three files in the FileList in sequence and appends their contents into **build/all-notes.txt**. FileList is suitable when the concatenation order is explicitly defined—for example, an introduction must precede the main content and conclusion.

You can visualize the result:

~~~text
01-intro.txt
      +
02-setup.txt
      +
03-usage.txt
      |
      v
build/all-notes.txt
~~~

If the source files contain:

~~~text
# Introduction
Welcome to the project.
~~~

and:

~~~text
# Setup
Install the required tools.
~~~

then the output is the content of the first file followed immediately by the content of the second file. Concat does not interpret document structure or headings; it performs raw data concatenation as configured.

### Using FileSet to Select Files by Pattern

If you need to concatenate all files with the same extension in a directory, you can use a FileSet:

~~~xml
<concat destfile="build/all-config.txt">
    <fileset dir="config/fragments">
        <include name="**/*.properties"/>
        <exclude name="**/local/**"/>
    </fileset>
</concat>
~~~

The FileSet selects properties files matching the include rule and excludes files under any **local** directory. The order of resources supplied by the collection determines the concatenation order. If content order matters for the result, use a FileList with an explicitly ordered list of files rather than relying on directory scan order.

## 2. Controlling the Destination File and Append Mode

The **destfile** attribute specifies the output file. When concat runs, content is written to this file.

The **append** attribute determines whether to append to an existing destination file:

~~~xml
<concat destfile="build/history.txt" append="true">
    <filelist dir="logs" files="today.txt"/>
</concat>
~~~

- **append="false"** is the default mode: output content replaces the existing content of the destination file.
- **append="true"**: new content is added to the end of the destination file if it already exists.

If the task runs repeatedly with **append="true"**, source content may be added multiple times. Therefore, only use append when you genuinely want to accumulate data across multiple build runs, such as building a cumulative log. For artifacts that must be reproduced identically from the same inputs, use the default overwrite mode.

Create the parent directory before writing the destination file if it does not yet exist:

~~~xml
<target name="merge-docs">
    <mkdir dir="build"/>
    <concat destfile="build/all-docs.txt">
        <filelist dir="docs/parts"
                  files="01-intro.txt,02-api.txt,03-faq.txt"/>
    </concat>
</target>
~~~

## 3. Encoding and Line Endings When Concatenating Text

When concatenating text files, pay attention to input and output encodings. Files may be saved in UTF-8, Windows-1252, or another encoding. If Ant reads a file with the wrong encoding, Vietnamese or non-ASCII characters can become corrupted.

Concat has two important attributes:

- **encoding**: encoding used to read input resources.
- **outputencoding**: encoding used to write the output.

For example, if all source files and the output are UTF-8:

~~~xml
<concat destfile="build/guide.txt"
        encoding="UTF-8"
        outputencoding="UTF-8">
    <filelist dir="docs/parts"
              files="01-intro.txt,02-setup.txt,03-faq.txt"/>
</concat>
~~~

If unspecified, Ant uses the JVM's or environment's default encoding for the respective operation. When builds run across multiple machines, do not rely on defaults if contents include Vietnamese or special characters. Standardize the encoding for both sources and output.

### Ensuring Each Part Ends with a Newline

A text file might not have a trailing newline character at the end. When concatenating the next file, the last line of the previous file can run directly into the first line of the next file.

For example, the first file does not end with a newline:

~~~text
server.port=8080
~~~

The next file starts with:

~~~text
spring.application.name=inventory
~~~

If concatenated verbatim, the result can become:

~~~text
server.port=8080spring.application.name=inventory
~~~

Use **fixlastline="true"** to ensure each input resource ends with a newline before appending the next resource:

~~~xml
<concat destfile="build/application.properties"
        encoding="UTF-8"
        outputencoding="UTF-8"
        fixlastline="true">
    <filelist dir="config/fragments"
              files="01-server.properties,02-application.properties"/>
</concat>
~~~

The **eol** attribute lets you specify the line ending style in the output. Common values include **lf**, **crlf**, **cr**, **unix**, **dos**, **mac**, and **asis**. Example creating a text file with LF line endings:

~~~xml
<concat destfile="build/combined.txt"
        encoding="UTF-8"
        outputencoding="UTF-8"
        fixlastline="true"
        eol="lf">
    <fileset dir="docs/parts">
        <include name="*.txt"/>
    </fileset>
</concat>
~~~

Choose the line ending required by the tool consuming the file. LF is commonly used in Unix-like environments and repositories; CRLF is common in Windows text files. If you need to preserve source line endings untouched, use **asis** and omit normalization.

## 4. Concatenating Text vs. Binary Data

By default, concat processes content as text: reading with an encoding, optionally normalizing line endings, and supporting text filtering mechanisms. For binary data, encoding conversion or newline insertion will corrupt the content.

Concat provides the **binary** attribute to concatenate binary data without treating it as text:

~~~xml
<concat destfile="build/payload.bin" binary="true">
    <filelist dir="payload/parts"
              files="part-01.bin,part-02.bin,part-03.bin"/>
</concat>
~~~

Only use this when the data format is specifically designed to concatenate byte chunks in order. You cannot arbitrarily concatenate two JAR, ZIP, or PNG files—or formats with headers, directories, or internal offsets—and expect a valid file. Byte concatenation only works when the protocol or data format defines such concatenation.

Do not use text-processing settings such as encoding, filter chains, or line endings on binary data. When processing binary files, explicitly specify **binary="true"** to prevent content transformation.

## 5. Resource Collections and Concatenation Order

Concat can accept multiple types of resource collections such as FileSet, FileList, or Path. Example:

~~~xml
<concat destfile="build/combined.txt" encoding="UTF-8">
    <filelist dir="docs" files="intro.txt,usage.txt"/>
    <fileset dir="docs/examples">
        <include name="*.txt"/>
    </fileset>
</concat>
~~~

Collections are processed in the order declared in the XML; resources within each collection are processed in the order provided by that collection. If content depends on an exact order, declare an explicit FileList or split parts into collections with controllable ordering.

FileList is suited for a finite list whose names and order are known:

~~~xml
<filelist dir="sql"
          files="001-schema.sql,002-data.sql,003-indexes.sql"/>
~~~

FileSet is suited for a set of files selected by pattern:

~~~xml
<fileset dir="sql">
    <include name="*.sql"/>
</fileset>
~~~

If migration order or configuration fragment order matters, do not rely on FileSet scan order. Enforce order using numeric filename prefixes and/or a FileList.

## 6. Using Header, Footer, and Filter Chains When Needed

Concat can prepend and append content via nested **header** and **footer** elements. This is useful when generating a combined file with a shared title or closing section.

~~~xml
<concat destfile="build/combined-report.txt"
        encoding="UTF-8"
        outputencoding="UTF-8"
        fixlastline="true">
    <header trim="yes">
        === Build Report ===
    </header>

    <fileset dir="reports">
        <include name="*.txt"/>
    </fileset>

    <footer trim="yes">
        === End of Report ===
    </footer>
</concat>
~~~

Header content is written before the resources; footer content is written after the resources. The **trim** attribute controls stripping leading/trailing whitespace from the header/footer text as configured. When input content needs to be transformed prior to concatenation, you can use a filter chain or filter set supported by the concat task.

For example, a filter chain can normalize or transform text line by line:

~~~xml
<concat destfile="build/normalized.txt" encoding="UTF-8">
    <filterchain>
        <striplinebreaks/>
    </filterchain>
    <fileset dir="docs/fragments">
        <include name="*.txt"/>
    </fileset>
</concat>
~~~

Filters modify content, so use them intentionally. If you only need verbatim concatenation, do not add filter chains or filter sets.

## 7. Updating Timestamps with `touch`

The **touch** task updates the last modified time of a file. If the file does not yet exist, the task creates an empty file.

Simple syntax:

~~~xml
<touch file="build/generated.stamp"/>
~~~

This creates **generated.stamp** if it does not exist; if it already exists, it updates the file's timestamp to the current time.

You can automatically create parent directories using **mkdirs="true"**:

~~~xml
<touch file="build/markers/compile.stamp" mkdirs="true"/>
~~~

This is useful when you simply need a marker file to record that a step completed or a state was established.

**Touch does not alter the content of an existing file.** It updates filesystem time metadata. However, many build tools rely on timestamps to decide whether to rerun a step, so changing timestamps can affect incremental build behavior.

## 8. Specifying a Time with `datetime` or `millis`

By default, touch uses the current time. When you need a deterministic timestamp, you can use the **datetime** or **millis** attribute.

### Using `datetime`

**datetime** accepts a date/time string; **pattern** specifies the format for parsing that string:

~~~xml
<touch file="build/release.marker"
       datetime="2026-11-12 09:30:00"
       pattern="yyyy-MM-dd HH:mm:ss"/>
~~~

In this example, the timestamp is set to the specified date and time. Pattern uses Java's `SimpleDateFormat` syntax. Timezone interpretation follows the JVM's default timezone if the string contains no timezone information.

### Using `millis`

**millis** accepts milliseconds since the Unix epoch (01-01-1970 UTC):

~~~xml
<touch file="build/fixed-time.marker"
       millis="1794475800000"/>
~~~

This is useful when a timestamp is supplied by another system as a number. Make sure the value is in milliseconds, not seconds.

Do not pass both **datetime** and **millis** in the same configuration. Choose one representation to avoid ambiguity. If a fixed time is not needed, letting the task use the current time is simpler.

## 9. Touching Multiple Files with a Resource Collection

Touch can accept nested resource collections to update timestamps across a group of files. Example:

~~~xml
<touch>
    <fileset dir="build/generated">
        <include name="**/*.java"/>
    </fileset>
</touch>
~~~

Ant updates the modification time of the files selected by the FileSet. You can use include/exclude to narrow the scope:

~~~xml
<touch>
    <fileset dir="build/docs">
        <include name="**/*.html"/>
        <exclude name="**/archive/**"/>
    </fileset>
</touch>
~~~

When using a fixed timestamp, place the attributes on the task:

~~~xml
<touch datetime="2026-11-12 09:30:00"
       pattern="yyyy-MM-dd HH:mm:ss">
    <fileset dir="build/generated">
        <include name="**/*.java"/>
    </fileset>
</touch>
~~~

Be cautious when touching a broad set of files. Updating the timestamps of many files can cause downstream tools to treat them as changed and rerun their work, even though file contents did not change.

## 10. Combining `concat` and `touch` in One Workflow

A common workflow is concatenating multiple text fragments into one combined file, then creating a marker indicating the assembly step has finished.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="documentation" default="assemble" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="parts.dir" location="docs/parts"/>
    <property name="combined.file" location="${build.dir}/guide.txt"/>
    <property name="stamp.file" location="${build.dir}/guide.stamp"/>

    <target name="prepare">
        <mkdir dir="${build.dir}"/>
    </target>

    <target name="assemble" depends="prepare"
            description="Concatenate documentation and write completion marker">

        <concat destfile="${combined.file}"
                encoding="UTF-8"
                outputencoding="UTF-8"
                fixlastline="true"
                eol="lf">
            <filelist dir="${parts.dir}"
                      files="01-intro.txt,02-install.txt,03-usage.txt"/>
        </concat>

        <touch file="${stamp.file}"/>
        <echo message="Created ${combined.file}"/>
        <echo message="Updated marker ${stamp.file}"/>
    </target>

</project>
~~~

When running **ant assemble**:

1. The **prepare** target creates the build directory.
2. The **concat** task reads the three files in the exact declared order.
3. Content is read and written using UTF-8; if a part lacks a trailing newline, the task adds one as configured.
4. The **guide.txt** file is created or overwritten.
5. The **touch** task creates or updates **guide.stamp** after concat finishes.
6. Messages are printed to inform the user that the output and marker have been updated.

The marker is a separate file containing no documentation content. It only records when the touch task ran. If concat fails, subsequent tasks in the same target normally do not run, so the marker is not updated as though the concatenation had succeeded.

## 11. Timestamps and Incremental Builds

Many tools determine whether inputs are stale by comparing modification times. For example, if a source file is newer than an output file, the tool may regenerate the output.

Touch can influence that comparison:

- Touching a source file makes its timestamp newer, which can trigger downstream steps to rerun.
- Touching an output file can make it appear newer than the sources, causing timestamp-based tools to skip regeneration.
- Touching a marker after generating an artifact can tell another step that the latest run completed.
- Setting timestamps to a past or future time can skew comparisons.

Therefore, do not use touch to mask stale outputs. A marker is meaningful only when updated after output generation succeeds and when incremental build rules actually consult that marker.

If you need to decide whether an output is still up to date relative to multiple source files, consider the **uptodate** task or an appropriate dependency mechanism. Touch only changes timestamps; it does not compare contents or detect which files changed.

For example, **uptodate** can set a property when the target file is no older than the source files:

~~~xml
<uptodate property="guide.current"
          targetfile="build/guide.txt">
    <srcfiles dir="docs/parts">
        <include name="*.txt"/>
    </srcfiles>
</uptodate>
~~~

You can then use the property to decide whether a target needs to run. Design markers and update conditions consistently so real source changes are never skipped.

## 12. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Contents of two files stick together on one line | Previous file lacks a trailing newline | Use **fixlastline="true"** or normalize sources |
| Vietnamese characters are corrupted | Incorrect input or output encoding | Declare appropriate **encoding** and **outputencoding**, typically UTF-8 |
| Concatenation output changes order | Using a FileSet when resource order is unspecified | Use a FileList with an explicit order |
| Old content remains at the end of the file | **append="true"** used across multiple builds | Use overwrite mode when reproducing output |
| Binary file is corrupted | Concatenated as text or line endings normalized | Use **binary="true"** if the format permits byte concatenation |
| Touch fails to create file | Parent directory does not exist or invalid path/write permissions | Create the directory first or use **mkdirs="true"**; verify permissions |
| Another build step reruns unexpectedly | Timestamp updated at the wrong time | Check where touch is used and timestamp comparison logic |
| Marker is newer while artifact is invalid | Marker updated before confirming artifact generation succeeded | Only touch the marker after the output-generating task finishes |

## 13. Usage Guidelines

- Use **concat** to merge content from resource collections into one output file.
- Use **FileList** when concatenation order matters; use **FileSet** when selecting by pattern.
- Only enable **append** when accumulating content across multiple runs.
- Specify encodings explicitly for multilingual text and choose appropriate line endings.
- Use **fixlastline** to prevent text sections from running together when sources lack trailing newlines.
- Only use **binary** when the data format permits direct byte concatenation.
- Use **touch** to create markers or update timestamps; remember existing file content is not altered.
- Update markers after output generation succeeds and avoid arbitrarily modifying source timestamps.
- Use **uptodate** or input/output checks when deciding whether to rerun a build.

Concat and Touch complement each other in file-processing workflows: concat produces combined content from input parts, while touch records timestamps for a file or group of files. By controlling resource order, encoding, line endings, and when markers are updated, Ant builds produce predictable outputs and integrate better with timestamp-based build steps.