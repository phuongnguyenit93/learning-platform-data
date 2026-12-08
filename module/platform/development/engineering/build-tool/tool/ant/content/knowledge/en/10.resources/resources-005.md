# Sorting and Selecting Resources with `sort`, `first`, and `last`

## Objectives

Apache Ant can work with collections of resources rather than only with individual files. A resource collection can come from a FileSet, DirSet, Path, or another resource collection. When you need to obtain resources in a specific order, Ant provides resource collections to sort and select a portion of a collection.

The three types to distinguish are:

- **sort** creates a new resource collection with resources ordered by a comparator.
- **first** selects a number of resources from the beginning of a collection.
- **last** selects a number of resources from the end of a collection.

They can be combined together. For example, to get the JAR file whose name comes first alphabetically, sort the JAR list by name and then select the first element. To get the most recently modified file, sort by modification date and then select the last element.

Crucially, **first and last do not sort resources on their own**. They select based on the existing order of the input collection. If the result needs to mean "smallest name", "oldest file", or "newest file", place `sort` inside `first` or `last`.

## 1. Resource Collections in Ant

A resource collection is a set of resources that a task can process. A resource can be a file, a directory, or another resource type supported by Ant.

Some common sources:

- FileSet selects files from a directory tree.
- DirSet selects directories from a directory tree.
- Path combines multiple path elements, FileSets, DirSets, or compatible collections.
- Resource collections such as `sort`, `first`, and `last` transform or filter an input set.

For example, a FileSet taking all JAR files in the `lib` directory:

~~~xml
<fileset id="all.jars" dir="lib">
    <include name="*.jar"/>
</fileset>
~~~

This FileSet is a resource source. We can place it inside a Path for reuse:

~~~xml
<path id="library.path">
    <fileset refid="all.jars"/>
</path>
~~~

Then, another resource collection can take this Path as input. Sorting or selecting resources does not alter the files on disk; it only produces a result set organized according to the declared rules.

## 2. `sort`: Sorting Resources

### 2.1. Basic Structure

`sort` takes a resource collection and a comparator to determine ordering:

~~~xml
<sort>
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
    <name/>
</sort>
~~~

In this example:

- FileSet supplies the JAR files to sort.
- `name` is the comparator comparing by resource name.
- `sort` returns the collection ordered by that comparator.

You can place `sort` inside a Path for use across multiple tasks:

~~~xml
<path id="sorted.libraries">
    <sort>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
        <name/>
    </sort>
</path>
~~~

This Path contains the resources in the order produced by `sort`. A task receiving the Path can process them in that order.

### 2.2. What Is a Comparator?

A comparator is a rule for comparing two resources. It determines which resource comes before and which comes after in the `sort` result.

Some commonly used comparators:

| Comparator | Sort Criterion | Use Case |
|---|---|---|
| name | Resource name | Sorting files by name |
| date | Last modification timestamp | Finding the oldest or newest file |
| size | Resource size | Ordering files from smallest to largest or vice versa via reversed order |
| exists | Existence status of the resource | Grouping existing and non-existing resources |
| type | Resource type | Separating files and directories |

The comparator is declared nested inside `sort`. For example, sorting configuration files by name:

~~~xml
<sort>
    <fileset dir="config">
        <include name="*.properties"/>
    </fileset>
    <name/>
</sort>
~~~

Or sorting resources by modification date:

~~~xml
<sort>
    <fileset dir="releases">
        <include name="*.zip"/>
    </fileset>
    <date/>
</sort>
~~~

When using `date`, the order is compared based on the resource's modification time. Combining it with `first` or `last` helps select the oldest or newest file.

### 2.3. Sorting by Name

The `name` comparator is useful when you need a predictable order:

~~~xml
<sort>
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
    <name/>
</sort>
~~~

Suppose the `lib` directory contains:

~~~text
zeta.jar
alpha.jar
core.jar
~~~

The result in ascending name order will be:

~~~text
alpha.jar
core.jar
zeta.jar
~~~

`sort` only changes the order in the returned collection. It does not rename files, move files, or rearrange physical directories on disk.

### 2.4. Sorting by Modification Date

The `date` comparator uses the modification timestamp of a resource:

~~~xml
<sort>
    <fileset dir="releases">
        <include name="*.zip"/>
    </fileset>
    <date/>
</sort>
~~~

In ascending chronological order, older files come first and newer files come later. Therefore:

- `first` after `sort` `date` selects the oldest file.
- `last` after `sort` `date` selects the newest file.

For example, if the files have the following modification times:

| File | Modification Time |
|---|---|
| app-1.0.zip | 08:00 |
| app-1.1.zip | 10:30 |
| app-1.2.zip | 14:15 |

After sorting by `date`, the order is `1.0`, `1.1`, `1.2`. Selecting `last` retrieves `app-1.2.zip`.

Modification date is filesystem metadata. It does not necessarily reflect the software version or release time according to business conventions. If you need to select the highest version by version number, use a comparison rule suited to the version format rather than assuming filename or modification date equals version.

### 2.5. Sorting by Size

The `size` comparator compares resource sizes. Example:

~~~xml
<sort>
    <fileset dir="uploads">
        <include name="*"/>
    </fileset>
    <size/>
</sort>
~~~

After sorting by `size`, resources are ordered by size. Combine with `first` to get the smallest resource, or `last` to get the largest resource.

If multiple files have the same size, this comparator does not automatically introduce a secondary business criterion like version name. When results need to be stable among tied resources, define a clear secondary criterion and check how the comparator in your Ant version handles ties.

### 2.6. `sort` Does Not Modify the Input Source

You can reuse the same source to create different orderings:

~~~xml
<path id="all.libraries">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<path id="libraries.by.name">
    <sort>
        <path refid="all.libraries"/>
        <name/>
    </sort>
</path>

<path id="libraries.by.date">
    <sort>
        <path refid="all.libraries"/>
        <date/>
    </sort>
</path>
~~~

The two resulting Paths apply two different comparators to the same source. This declaration does not modify the FileSet or change the JAR files on disk.

## 3. `first`: Selecting Resources from the Start of a Collection

### 3.1. Basic Structure

`first` takes resources from the beginning of an input collection. The `count` attribute specifies how many resources to take:

~~~xml
<first count="1">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</first>
~~~

This example selects the first resource from the FileSet. Without specifying a prior order, "first" simply means the first element in the order supplied by the collection; you cannot infer that it is the file with the smallest name or the newest file.

To select the file whose name comes first alphabetically, combine `first` with `sort`:

~~~xml
<first count="1">
    <sort>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
        <name/>
    </sort>
</first>
~~~

The processing sequence is:

1. FileSet collects the JAR files.
2. `sort` orders them by name.
3. `first` takes the first resource from the sorted result.

### 3.2. Selecting Multiple Leading Resources

`count` can be greater than one to take a group of elements from the start of the collection:

~~~xml
<first count="3">
    <sort>
        <fileset dir="releases">
            <include name="*.zip"/>
        </fileset>
        <name/>
    </sort>
</first>
~~~

This example takes the first three resources after sorting by name. It is useful when you need to process a limited number of resources in a defined order.

If the collection has fewer resources than `count`, the result contains only the available resources. `first` does not synthesize extra elements to meet the requested count.

## 4. `last`: Selecting Resources from the End of a Collection

### 4.1. Basic Structure

`last` takes resources from the end of an input collection:

~~~xml
<last count="1">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</last>
~~~

Like `first`, `last` does not sort on its own. If the input source is not sorted by a specific criterion, the last element is merely the last element in the order supplied by the source.

To select the filename that comes last alphabetically, place `last` around `sort` `name`:

~~~xml
<last count="1">
    <sort>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
        <name/>
    </sort>
</last>
~~~

### 4.2. Selecting the Most Recently Modified File

A common use case is retrieving the latest archive by modification time:

~~~xml
<last count="1">
    <sort>
        <fileset dir="releases">
            <include name="*.zip"/>
        </fileset>
        <date/>
    </sort>
</last>
~~~

`sort` `date` places older resources first and newer ones later; `last` selects the element at the end, i.e., the resource with the newest modification time in the scanned set.

Conversely, if you want the oldest file, use `first` with the same `date` comparator.

### 4.3. Selecting Multiple Trailing Resources

~~~xml
<last count="3">
    <sort>
        <fileset dir="releases">
            <include name="*.zip"/>
        </fileset>
        <date/>
    </sort>
</last>
~~~

This configuration takes the last three resources in the collection sorted by modification date. It is suitable when you want to process a group of the most recent archives, such as backing up or reporting on several recent builds.

Distinguish between selecting "the three newest files by modification date" and "the three releases with the highest version numbers". The two concepts coincide only if your naming and metadata update process guarantees it.

## 5. Combining `sort`, `first`, and `last`

### 5.1. Sort First, Select After

A common pattern has the form:

~~~xml
<first count="1">
    <sort>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
        <name/>
    </sort>
</first>
~~~

You can read the structure from the inside out:

- FileSet defines the resource source.
- `sort` defines the order.
- `first` or `last` takes a portion from the sorted collection.

Nesting order is critical. Placing `first` outside `sort` as in the example causes Ant to sort the entire source and then select the first element. Selecting first and sorting afterward only sorts a subset already chosen in input order; the two workflows are not equivalent.

### 5.2. Comparing Common Requirements

| Requirement | Structure |
|---|---|
| File with smallest name | first + sort + name |
| File with largest name | last + sort + name |
| Oldest file | first + sort + date |
| Newest file | last + sort + date |
| Smallest file | first + sort + size |
| Largest file | last + sort + size |
| First three files by name | first count="3" + sort + name |
| Three most recently modified files | last count="3" + sort + date |

The terms "smallest" and "largest" in the table refer to the order of the corresponding comparator. For `date`, it is modification time; for `size`, it is size; for `name`, it is name comparison.

### 5.3. Combining with Path for Reuse

You can assign collections to Paths with IDs and reference them later:

~~~xml
<project name="resource-selection" default="inspect" basedir=".">
    <path id="all.archives">
        <fileset dir="releases">
            <include name="*.zip"/>
        </fileset>
    </path>

    <path id="archives.by.date">
        <sort>
            <path refid="all.archives"/>
            <date/>
        </sort>
    </path>

    <path id="newest.archive">
        <last count="1">
            <path refid="archives.by.date"/>
        </last>
    </path>

    <path id="oldest.archive">
        <first count="1">
            <path refid="archives.by.date"/>
        </first>
    </path>

    <target name="inspect">
        <pathconvert property="newest.file" refid="newest.archive"/>
        <pathconvert property="oldest.file" refid="oldest.archive"/>

        <echo message="Newest archive: ${newest.file}"/>
        <echo message="Oldest archive: ${oldest.file}"/>
    </target>
</project>
~~~

Here:

1. `all.archives` is the initial source.
2. `archives.by.date` is the source sorted by modification time.
3. `newest.archive` selects the last element.
4. `oldest.archive` selects the first element.
5. The `inspect` target converts the results to strings for display in the log.

Placing collections in Paths with IDs avoids repeating the same FileSet in multiple places, while clarifying which source is sorted and which is selected.

## 6. Using Results in Tasks

Resource collections are not only for printing lists. Many Ant tasks accept nested resource collections and can directly process the results of `sort`, `first`, or `last`.

### 6.1. Copying a Selected File

Example copying the JAR whose name comes first:

~~~xml
<target name="copy-first-library">
    <copy todir="build/selected-libraries">
        <first count="1">
            <sort>
                <fileset dir="lib">
                    <include name="*.jar"/>
                </fileset>
                <name/>
            </sort>
        </first>
    </copy>
</target>
~~~

The `copy` task receives a resource collection containing only the selected resource. Copying happens only when the target runs; `first` and `sort` do not move or alter source files on their own.

### 6.2. Copying the Latest Archive

~~~xml
<target name="copy-latest-release">
    <copy todir="build/latest">
        <last count="1">
            <sort>
                <fileset dir="releases">
                    <include name="*.zip"/>
                </fileset>
                <date/>
            </sort>
        </last>
    </copy>
</target>
~~~

This example selects the archive with the latest modification time and passes it to `copy`. If the `releases` directory has no ZIP files, the resulting collection is empty and no files are copied. If the workflow requires at least one archive, add an existence check step before copying.

### 6.3. Selecting a Resource in a Classpath

You can place the selection result into a Path:

~~~xml
<path id="one.library">
    <first count="1">
        <sort>
            <fileset dir="lib">
                <include name="*.jar"/>
            </fileset>
            <name/>
        </sort>
    </first>
</path>
~~~

A compilation task or another task supporting a Path classpath attribute can reference this ID. This is useful when only one element from a library set is needed according to a defined rule.

However, an application's classpath typically requires all dependent libraries. Only use `first` or `last` when the actual requirement is selecting one or a small subset of resources, not as a way to arbitrarily truncate a classpath.

## 7. Handling Ties and Stability

### 7.1. Two Resources with the Same Comparator Value

If two files have the same comparison name, the same modification timestamp, or the same size, the comparator in use cannot distinguish between them on that criterion.

For example, two archives might share the same timestamp because they were copied from the same source. In that case, sorting by `date` alone is insufficient to express a meaningful business selection rule.

Before using `last` to get "the newest file", determine:

- Are timestamps genuinely updated for each release?
- Is it possible for two files to have the same timestamp?
- In case of a tie, which selection rule is acceptable?

If a unique and reproducible result is required, design an additional distinguishing criterion or name files so they can be sorted according to business conventions.

### 7.2. Do Not Arbitrarily Infer Versions from Names

Name sorting is typically string comparison, not numeric version comparison following semantic versioning rules.

Example names:

~~~text
app-1.9.zip
app-1.10.zip
~~~

Lexicographical order may differ from the version order humans expect. Therefore, sorting by `name` does not always select the latest release by version.

If names contain version numbers, use fixed-width naming conventions when appropriate, or build a dedicated version-determination step. Do not treat a `name` sort result as the highest version without checking the comparison rules.

### 7.3. Do Not Rely on Arbitrary Scan Order

FileSet determines which files match a pattern, but if business requirements depend on order, use `sort` to explicitly state the criterion. Do not use `first` or `last` directly and assume Ant will always return the same file across all environments.

Order can be affected by directory structure, filesystem, how resources are created, or how the collection is built. Explicit sorting makes the buildfile's intent easier to understand and verify.

## 8. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `first` always picks a different file than expected | Source has not been sorted by the desired criterion | Place `sort` inside `first` |
| `last` does not pick the newest file | Collection is not sorted by `date` or comparator does not reflect release time | Use `sort` `date` then `last` |
| No results | FileSet is empty, pattern is wrong, or root directory has no matching resources | Check `dir`, `include`, and `exclude` |
| Results vary across environments | Relying on source order without explicit sorting | Choose an explicit comparator |
| File with higher version is not selected | `name` sort compares strings, not numeric versions | Use an appropriate versioning rule |
| Only a few files are processed | `count` limits the number selected | Check the `count` value |
| Sort does not behave as expected | Comparator does not match the resource type or data | Choose the right comparator and check metadata |
| Task does not accept collection | Task or attribute in use does not support that resource collection | Check how the task accepts Path/resource collections in your Ant version |

### 8.1. Checking the Source Before Selecting

First, confirm that the FileSet has resources:

~~~xml
<path id="all.jars">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<target name="inspect-all">
    <pathconvert property="all.jar.names" refid="all.jars"/>
    <echo message="Available JARs: ${all.jar.names}"/>
</target>
~~~

Only after confirming the source is non-empty should you add `sort` and `first`/`last`. This helps separate resource selection bugs from directory or pattern configuration errors.

### 8.2. Checking the Count After Selecting

Set `count` explicitly so readers clearly see the intent:

~~~xml
<first count="1">
    <sort>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
        <name/>
    </sort>
</first>
~~~

If three resources are needed, use `count` equal to three. Do not confuse `count` with an input limit for `sort`; it is the number of resources returned by `first` or `last`.

### 8.3. Checking the Ant Version

`sort`, `first`, and `last` are resource collections. The buildfile must run with an Ant version that supports the resource collection types and comparators used.

If builds run across multiple machines, standardize the Ant version across development and CI environments. When Ant reports an unrecognized nested element or resource collection, check the tool version and syntax for that data type before changing selection logic.

## 9. Decision Table

| Question | Approach |
|---|---|
| Want to sort all resources by name? | Use `sort` with `name` |
| Want to select the file with the leading name? | Use `first` wrapping `sort` `name` |
| Want to select the file with the trailing name? | Use `last` wrapping `sort` `name` |
| Want to get the oldest file by timestamp? | Use `first` wrapping `sort` `date` |
| Want to get the newest file by timestamp? | Use `last` wrapping `sort` `date` |
| Want to get several leading or trailing elements? | Set `count` on `first` or `last` |
| Want to use the same source for multiple selections? | Declare the source with an ID and reference it |
| Want to modify files on disk? | Use tasks like `copy`, `move`, or `delete` after selecting |
| Want to select the highest version? | Use a version comparison rule; do not rely on string names by default |

## 10. Self-Check When Combining `sort`, `first`, and `last`

Before placing a resource collection into a target, ask yourself:

1. Is the resource source a FileSet, DirSet, Path, or another collection?
2. Can the source be empty? If empty, how should the target handle it?
3. Is the sorting criterion name, modification date, size, or resource type?
4. Does the comparator truly represent the concept of "first" or "newest" required by the task?
5. Is `first` or `last` placed after `sort`, or is it selecting directly from source order?
6. Does `count` match the number of items to process?
7. Could two resources tie according to the comparator?
8. Does the receiving task support the resource collection being used?
9. Should the resulting list be inspected and displayed before performing file operations?

When writing buildfiles, treat `sort` as the step that defines ordering, and `first` and `last` as steps that take a slice of the collection in that order. Separating these two responsibilities makes resource selection rules transparent, reusable, and less dependent on default scan order.
