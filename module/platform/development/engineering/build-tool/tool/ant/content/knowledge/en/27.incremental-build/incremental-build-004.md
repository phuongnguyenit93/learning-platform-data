# Managing Groups of Sources and Outputs with dependset

In an Ant build, an output sometimes depends on multiple input files simultaneously. For example, a set of HTML documentation pages may be generated from multiple XML files, a main XSLT stylesheet, imported stylesheets, DTDs or XSDs, and the build file itself. If any input changes, the entire group of HTML files may need to be regenerated.

The `<dependset>` task supports this kind of dependency relationship. It compares a group of source files against a group of target files. If it detects that any target file is older than any source file, Ant deletes the entire group of target files. Then, an output-generating task such as `<xslt>`, `<copy>`, or another tool can recreate the deleted files.

The key point is that `dependset` only manages the validity of an output group by deleting stale files. It does not compile, transform, or recreate them itself. The build must have a subsequent step to generate the outputs.

## 1. When Is dependset Needed?

Many Ant tasks can inspect their own inputs and outputs. For example, `<javac>` checks modification times of source code and corresponding classes; `<copy>` and `<xslt>` also have their own mechanisms for handling stale outputs.

However, there are dependency relationships that an output-generating task does not know about or cannot determine on its own. For example:

- Multiple HTML pages all depend on a shared stylesheet.
- An XML document depends on an indirectly referenced DTD or XSD.
- A group of reports depends on multiple configuration files.
- Generated files depend on a generator script or the build file.
- Multiple output files must be kept synchronized with a set of input data.

If the output-generating task inspects only part of the sources, it may not know that an auxiliary file has changed. `dependset` allows declaring those additional relationships at the build level.

For example, the XSLT task may know about the XML file and the directly passed stylesheet, but not necessarily track DTDs or imported stylesheets in the way the project requires. Those dependent files can be declared in dependset.

## 2. How dependset Works

A dependset has two groups:

- **Source files:** input files that can make results stale.
- **Target files:** output files that must be deleted when determined to be no longer valid based on modification times.

The task compares each source against the target files. If any target is older than any source, the entire target set is deleted.

~~~text
Source group
  +-- input-1.xml
  +-- input-2.xml
  +-- main.xsl
  +-- common.xsl
  +-- catalog.dtd
          |
          | compare modification times
          v
Output group
  +-- input-1.html
  +-- input-2.html
  +-- index.html

If one source is newer than one target:
  -> delete the entire target group
  -> output-generating task runs again
~~~

For example, if `common.xsl` changes, every HTML page declared in `targetfileset` may need regeneration. Dependset deletes the entire HTML group so the subsequent XSLT step regenerates them.

This is a group-level mechanism, not a mechanism that pairs each source with a single corresponding output. If one source changes, all targets in the group are deleted, even individual targets that might not directly depend on that source.

## 3. Syntax and Nested Elements

The `dependset` task accepts source and target groups via nested elements:

| Element | Data Type | Role |
|---|---|---|
| `srcfileset` | FileSet | Selects source files by directory and include/exclude patterns |
| `srcfilelist` | FileList | Explicitly lists source files |
| `targetfileset` | FileSet | Selects target files to be checked and potentially deleted |
| `targetfilelist` | FileList | Explicitly lists target files |
| `sources` | Resource collection | General source collection, supported since Ant 1.7 |
| `targets` | Path | Target file path group, supported since Ant 1.7 |

At least one source group and one target group are required. Multiple filesets or filelists can be declared on each side.

A basic example:

~~~xml
<dependset>
    <srcfileset dir="src/xml"
                includes="**/*.xml" />
    <srcfileset dir="src/xsl"
                includes="**/*.xsl" />
    <targetfileset dir="build/html"
                   includes="**/*.html" />
</dependset>
~~~

In this example:

- All XML files in `src/xml` are sources.
- All XSL files in `src/xsl` are sources.
- All HTML files in `build/html` are targets.
- If a stale time relationship exists between any source and any target, all selected HTML files are deleted.

The task does not have `srcdir` or `destdir` attributes like some directory-processing tasks. Source and target scopes are defined via nested elements.

## 4. Distinguishing FileSet and FileList

This is an important choice when constructing a dependset.

### 4.1. FileSet: Selecting Existing Files by Pattern

FileSet is suitable when you want to select files matching patterns and do not treat a nonexistent file as a dependency failure. FileSet includes only files that actually exist and match include/exclude patterns.

Example:

~~~xml
<dependset>
    <srcfileset dir="src/schema"
                includes="**/*.xsd" />
    <targetfileset dir="build/generated"
                   includes="**/*.java" />
</dependset>
~~~

If an XSD file does not exist, it is not selected into the source fileset. Thus, a missing file is not automatically treated as a newer source. If the XSD is a required input, check its existence separately with `<available>` and `<fail>`.

### 4.2. FileList: Explicitly Listing Required Files

FileList is suitable when you want to declare exact files and treat a listed file that does not exist as a stale state.

Example:

~~~xml
<dependset>
    <srcfilelist dir="config"
                 files="application.properties,logging.properties" />
    <targetfilelist dir="build/generated"
                    files="application-config.xml" />
</dependset>
~~~

If a file in the source or target list does not exist, dependset considers that the target group needs to be deleted. This is useful when the file list is a fixed contract of the build and missing any file means the outputs are no longer trustworthy.

### 4.3. Quick Comparison

| Need | Recommended |
|---|---|
| Select all existing files by wildcard | FileSet |
| Ignore unexpectedly nonexistent files | FileSet |
| Declare a fixed list of files | FileList |
| Treat a listed but missing file as stale input/output | FileList |
| Filter by include/exclude | FileSet |
| Check an exact group of known file names | FileList |

If a required source file is missing, dependset may delete targets without reporting a configuration error in the way a dedicated validation step would. Then, the generator may fail due to the missing source. To report errors early and clearly, add `available` and `fail` before dependset.

## 5. Example: Regenerating All HTML Documentation When Sources Change

Suppose a project generates HTML from XML and XSLT:

~~~text
docs/
├── xml/
│   ├── guide.xml
│   └── reference.xml
├── xsl/
│   ├── main.xsl
│   └── common.xsl
└── dtd/
    └── guide.dtd

build/
└── html/
    ├── guide.html
    └── reference.html
~~~

The HTML pages depend on:

- Each corresponding XML file.
- The main stylesheet `main.xsl`.
- The shared stylesheet `common.xsl`.
- The DTD used in the documents.
- The build file, if processing configuration changes.

You can write:

~~~xml
<property name="docs.xml.dir" location="${basedir}/docs/xml" />
<property name="docs.xsl.dir" location="${basedir}/docs/xsl" />
<property name="docs.dtd.dir" location="${basedir}/docs/dtd" />
<property name="docs.html.dir" location="${basedir}/build/html" />

<target name="generate-docs">
    <mkdir dir="${docs.html.dir}" />

    <dependset verbose="true">
        <srcfileset dir="${docs.xml.dir}"
                    includes="**/*.xml" />
        <srcfileset dir="${docs.xsl.dir}"
                    includes="**/*.xsl" />
        <srcfilelist dir="${docs.dtd.dir}"
                     files="guide.dtd" />
        <srcfilelist dir="${basedir}"
                     files="build.xml" />
        <targetfileset dir="${docs.html.dir}"
                       includes="**/*.html" />
    </dependset>

    <xslt basedir="${docs.xml.dir}"
          destdir="${docs.html.dir}"
          style="${docs.xsl.dir}/main.xsl">
        <include name="**/*.xml" />
    </xslt>
</target>
~~~

Before running XSLT, dependset checks the inputs. If any source is newer than any HTML file, all selected HTML files are deleted. Then, the XSLT task runs and regenerates the output pages.

The `verbose="true"` attribute tells Ant to log information about deleted targets and the reason for deletion. This attribute is helpful when investigating why the entire output group was regenerated. `verbose` has been supported since Ant 1.8.0; if the project uses an older version, verify compatibility or omit this attribute.

The example assumes sources, stylesheets, and DTD exist. If the DTD is required but missing, a separate validation step should report an error before running XSLT.

## 6. Example: A Single Output Depending on Multiple Configurations

A generated XML configuration file may depend on multiple properties files, a schema, and the build script.

~~~xml
<property name="config.src.dir"
          location="${basedir}/config/source" />
<property name="config.schema.dir"
          location="${basedir}/config/schema" />
<property name="generated.dir"
          location="${basedir}/build/generated-config" />

<target name="generate-application-config">
    <mkdir dir="${generated.dir}" />

    <dependset verbose="true">
        <srcfileset dir="${config.src.dir}"
                    includes="**/*.properties" />
        <srcfilelist dir="${config.schema.dir}"
                     files="application-config.xsd" />
        <srcfilelist dir="${basedir}"
                     files="build.xml" />
        <targetfilelist dir="${generated.dir}"
                        files="application-config.xml" />
    </dependset>

    <!-- Invoke the actual generator to produce application-config.xml. -->
</target>
~~~

In this example, the generator is invoked after dependset. The comment merely marks where the project's configuration-generation task or program should be integrated; it is not an executable task.

If one of the sources changes, `application-config.xml` is deleted. The generator must recreate that file. If the generator is not called or fails to produce the output, the build should fail rather than continuing to package a missing configuration.

## 7. Handling Multiple Independent Output Groups

Not all outputs depend on the same set of sources. If all targets are lumped into a single dependset, a small change in one source group can delete unrelated outputs.

For example, a project has API documentation and operational reports:

~~~xml
<target name="invalidate-api-docs">
    <dependset>
        <srcfileset dir="src/api"
                    includes="**/*.xml" />
        <srcfileset dir="src/api/xsl"
                    includes="**/*.xsl" />
        <targetfileset dir="build/api-docs"
                       includes="**/*.html" />
    </dependset>
</target>

<target name="invalidate-ops-reports">
    <dependset>
        <srcfileset dir="config/reports"
                    includes="**/*.properties" />
        <srcfileset dir="src/report-templates"
                    includes="**/*.xml" />
        <targetfileset dir="build/ops-reports"
                       includes="**/*.pdf" />
    </dependset>
</target>
~~~

Each dependset manages a separate group of outputs. If report configuration changes, only the PDF group is deleted; API documentation is unaffected.

Divide groups along actual dependency boundaries. The larger a group is, the more likely unnecessary outputs get regenerated; groups that are too small make the build file verbose and harder to maintain. The goal is for each target group to share the set of sources that can invalidate it.

## 8. dependset Does Not Pair Individual Sources with Individual Targets

A common misconception is that dependset creates a one-to-one relationship by file name or relative path.

Suppose you have:

~~~text
sources/
├── a.xml
└── b.xml

targets/
├── a.html
└── b.html
~~~

The declaration:

~~~xml
<dependset>
    <srcfileset dir="sources" includes="*.xml" />
    <targetfileset dir="targets" includes="*.html" />
</dependset>
~~~

does NOT mean:

- `a.xml` is checked only against `a.html`.
- `b.xml` is checked only against `b.html`.

Instead, each source is compared against the target group. If any target is older than any source, all targets in the group are deleted.

If you need one-to-one or mapped checking, use a more appropriate mechanism such as `<uptodate>`, a mapper, or the built-in incremental capability of the output-generating task. Dependset is appropriate when all targets are treated as a synchronized group depending on all sources.

## 9. Distinguishing dependset from depend and uptodate

These tasks all deal with dependencies or staleness, but their purposes differ:

| Task | Scope | Action |
|---|---|---|
| `dependset` | Arbitrary group of source files and group of target files | Deletes the entire target group if any source/target relationship is stale |
| `depend` | Dependency relationships between Java classes | Analyzes bytecode and deletes classes depending on stale classes to force recompilation |
| `uptodate` | Checks one or more sources against targets, often with a mapper | Sets a property indicating whether targets are up to date |
| `javac` | Java source code and class outputs | Decides which sources need compilation using the task's mechanism |

Use `dependset` when dependencies cannot be inferred directly from file names or content known to the output-generating task. Use `depend` when Java class dependency analysis is needed. Use `uptodate` when you want to set a property or condition to decide whether a target needs to run.

For example, do not replace javac's incremental mechanism with dependset over the entire classes directory if the goal is to recompile only changed classes. Dependset can delete the entire group of target classes and force javac to recompile more than necessary.

## 10. Execution Order: dependset Must Run Before the Generator

Dependset only deletes targets. Therefore, it must be executed before the task that regenerates outputs.

A properly ordered target setup:

~~~xml
<target name="prepare-generated-files">
    <dependset>
        <srcfileset dir="src/templates"
                    includes="**/*.xml" />
        <srcfileset dir="src/styles"
                    includes="**/*.xsl" />
        <targetfileset dir="build/generated"
                       includes="**/*.html" />
    </dependset>
</target>

<target name="generate" depends="prepare-generated-files">
    <xslt basedir="src/templates"
          destdir="build/generated"
          style="src/styles/main.xsl">
        <include name="**/*.xml" />
    </xslt>
</target>
~~~

The `generate` target depends on `prepare-generated-files`, so dependset runs first. After the target fileset is deleted, XSLT can recreate the missing files.

If dependset is placed after XSLT, the build could generate outputs and immediately delete them. If there is no regeneration target after dependset, outputs will disappear and subsequent packaging steps may fail.

## 11. Handling Missing Inputs or Outputs

### 11.1. FileList Treats Missing Files as Stale

When using FileList, a listed file that does not exist causes the entire target set to be deleted. This behavior is useful when those files must participate in the result.

However, dependset does not replace validation. If a required source file is missing, the generator may fail later. To report a clear error, add a check:

~~~xml
<target name="validate-schema">
    <available file="config/schema/application-config.xsd"
               type="file"
               property="schema.present" />
    <fail unless="schema.present"
          message="Required schema file is missing" />
</target>
~~~

Then make the target using dependset depend on validation.

### 11.2. FileSet Ignores Nonexistent Files

FileSet selects only existing files matching patterns. If an expected file is deleted from the source tree, the fileset may exclude it from the source group. When that absence must cause outputs to be regenerated or raise an error, use FileList for fixed files or add a dedicated validation step.

### 11.3. Missing Targets

If a target is explicitly listed via FileList but does not exist, dependset treats the target group as needing refresh. If `targetfileset` selects only existing files, nonexistent files are not in the selected set; the subsequent output-generating task still needs to be capable of creating the missing files.

For required outputs, verify after the generator using `available` and `fail` to ensure the file was actually produced.

## 12. Modification Time Comparison and Timestamp Limitations

Dependset relies on file modification times rather than comparing contents or checksums. Therefore:

- Content changes that preserve timestamps may not be detected.
- Copying files may alter timestamps depending on how copying is performed.
- Filesystems vary in timestamp precision.
- Clocks between machines or data sources may be out of sync.
- Extracted archives may preserve or reset timestamps depending on the tool.

If the build depends on exact contents, checksum or hash-based verification may be needed in a separate step. Dependset is suited to timestamp-based incremental builds in environments with consistent file update workflows.

Do not treat dependset as a mechanism that detects every content change. If artifact generation pulls sources from another system or synchronizes across machines with skewed clocks, consider an additional verification step.

## 13. Using verbose for Diagnostics

The `verbose` attribute helps show why targets were deleted:

~~~xml
<dependset verbose="true">
    <srcfileset dir="src/xml"
                includes="**/*.xml" />
    <srcfileset dir="src/xsl"
                includes="**/*.xsl" />
    <targetfileset dir="build/html"
                   includes="**/*.html" />
</dependset>
~~~

In verbose mode, Ant logs the deleted targets and information about the sources/targets that caused the group to be considered stale. This is useful when a build unexpectedly regenerates all outputs.

If the build log becomes too long, enable verbose only during investigation or in diagnostic jobs. This attribute does not alter comparison rules; it only increases log output.

## 14. Cases Where dependset Should Not Be Used

Do not use dependset if:

- Each source affects only a single separate output and the task already has an accurate incremental mechanism.
- Only targets corresponding to changed sources should be deleted.
- Content comparison is needed instead of timestamps.
- Outputs cannot be automatically regenerated after deletion.
- The target group contains user-created files or non-reproducible data.
- There is no safe, clear way to define the target directory and patterns.

Because dependset deletes the entire target group, ensure all files in the group are build-managed outputs that can be regenerated. Never include source files, user data, or released artifacts in `targetfileset`.

If you only need to clear a group of easily regenerated caches, dependset may be appropriate. If targets are manually edited user reports, deleting the group will cause data loss.

## 15. Complete Example with Verify and Generate Targets

The following build file demonstrates the full sequence of checking sources, deleting stale outputs, regenerating documentation, and verifying results:

~~~xml
<project name="documentation-build" default="generate-docs" basedir=".">

    <property name="source.xml.dir"
              location="${basedir}/docs/xml" />
    <property name="source.xsl.dir"
              location="${basedir}/docs/xsl" />
    <property name="source.dtd.dir"
              location="${basedir}/docs/dtd" />
    <property name="output.html.dir"
              location="${basedir}/build/html" />

    <target name="validate-doc-inputs">
        <available file="${source.xsl.dir}/main.xsl"
                   type="file"
                   property="main.stylesheet.present" />
        <available file="${source.dtd.dir}/guide.dtd"
                   type="file"
                   property="guide.dtd.present" />

        <fail unless="main.stylesheet.present"
              message="Missing main XSL stylesheet" />
        <fail unless="guide.dtd.present"
              message="Missing required guide DTD" />
    </target>

    <target name="prepare-doc-output"
            depends="validate-doc-inputs">
        <mkdir dir="${output.html.dir}" />

        <dependset verbose="true">
            <srcfileset dir="${source.xml.dir}"
                        includes="**/*.xml" />
            <srcfileset dir="${source.xsl.dir}"
                        includes="**/*.xsl" />
            <srcfilelist dir="${source.dtd.dir}"
                         files="guide.dtd" />
            <srcfilelist dir="${basedir}"
                         files="build.xml" />
            <targetfileset dir="${output.html.dir}"
                           includes="**/*.html" />
        </dependset>
    </target>

    <target name="generate-docs"
            depends="prepare-doc-output">
        <xslt basedir="${source.xml.dir}"
              destdir="${output.html.dir}"
              style="${source.xsl.dir}/main.xsl">
            <include name="**/*.xml" />
        </xslt>

        <available file="${output.html.dir}/guide.html"
                   type="file"
                   property="guide.html.present" />
        <fail unless="guide.html.present"
              message="Documentation output guide.html was not generated" />
    </target>

</project>
~~~

This is a structural example. If HTML file names are derived from XML file names by a different rule, adjust the final verification path. If there are multiple input documents, check the full list of required outputs rather than only one representative file.

The `validate-doc-inputs` target ensures fixed sources are present. The `prepare-doc-output` target runs dependset before the generator. The `generate-docs` target generates HTML and confirms that the critical output exists.

## 16. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| All outputs deleted even though only one source changed | Dependset invalidates by group | Split into multiple target groups with separate source dependencies |
| Required source is missing yet dependset does not react | Sources selected via FileSet so nonexistent files are not in the set | Use FileList for fixed files or add available/fail |
| Targets are not recreated after deletion | Dependset only deletes, it does not generate outputs | Place generator after dependset and declare target ordering |
| Build regenerates outputs on every run | Source timestamps are always newer than targets or targets are not produced | Check timestamps, paths, and output directory |
| Content changed yet targets were not deleted | Timestamps unchanged or insufficient precision | Use checksums or a custom content-check mechanism |
| Unrelated output group was also deleted | Combined independent relationships into the same targetfileset | Separate dependsets by dependency group |
| Cannot see why targets were deleted | verbose is not enabled | Enable verbose during investigation |
| FileList causes invalidation even though file does not exist | FileList treats listed but missing files as out-of-date | Confirm file must exist or switch to FileSet if it should be ignored |
| Build does not report missing source file clearly | Dependset only invalidates targets, not business validation | Use available and fail before dependset |
| Targetfileset accidentally selects user data | Overly broad include or pointing to wrong directory | Restrict output directory and patterns to regenerable files |

## 17. Checklist for Using dependset

- [ ] Clearly identified the source group that can invalidate outputs.
- [ ] Confirmed all targets are build-managed outputs that can be regenerated.
- [ ] Chosen FileSet or FileList according to missing-file handling policy.
- [ ] Declared at least one source group and one target group.
- [ ] Understood that one stale relationship deletes the entire target group.
- [ ] Split independent target groups to avoid overly broad invalidation.
- [ ] Placed dependset before output-generating tasks.
- [ ] Included a generator step running after targets are deleted.
- [ ] Validated required sources separately.
- [ ] Verified outputs after the generator.
- [ ] Enabled verbose when investigating target deletions.
- [ ] Considered timestamp limitations and checksum requirements.

## 18. Maintenance Principles

- Use dependset for group-level dependencies that output-generating tasks do not fully track on their own.
- Declare sources with `srcfileset` or `srcfilelist` and targets with `targetfileset` or `targetfilelist`.
- Use FileSet to select existing files by pattern; use FileList when listed but missing files must invalidate the output group.
- Remember that a target older than any source causes the entire target group to be deleted.
- Do not treat dependset as an output-generating or content-checking task.
- Place the generator after dependset and ensure the generator can recreate every deleted file.
- Split source/target groups along real dependency boundaries.
- Never place user files or non-reproducible data in the target set.
- Use verbose to inspect invalidation reasons when needed.
- Add validation or checksums if timestamps alone are insufficient to guarantee results.

`dependset` is useful when multiple outputs must be refreshed together because they depend on a shared group of sources. By accurately scoping filesets/filelists, understanding group-wide deletion behavior, and placing generators right after the check step, an Ant build can manage indirect dependencies that output-generating tasks do not recognize automatically.
