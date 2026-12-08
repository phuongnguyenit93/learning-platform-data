# Skipping Work When Outputs Are Valid Using uptodate and Conditions

## 1. Incremental Builds and Output Validity Checks

A build can produce many outputs from the same set of inputs: compiling source code, generating documentation, transforming XML, creating resources, or packaging data. If inputs have not changed, re-running all work can take time without producing new results.

An **incremental build** re-executes only work whose inputs changed or whose outputs are no longer valid. Apache Ant supports this approach through the `uptodate` task, tasks with built-in checking mechanisms such as `javac`, and a condition system for selecting targets to run.

The `uptodate` task compares the modification times of source files against target files. If the target file is newer than all checked sources, Ant sets a property. Downstream targets can use `if` or `unless` to skip the corresponding work.

Basic flow:

```text
Sources and configuration
       |
       v
uptodate check
       |
       +---- Output is fresh ----> Skip generation step
       |
       +---- Output stale/missing ---> Run generation step
                                           |
                                           v
                                     Update output
```

Three responsibilities should be distinguished:

- `uptodate` **evaluates** whether an output is still fresh according to comparison rules.
- `condition` **combines** one or more conditions into a property.
- `if` and `unless` on a target **decide** whether the target is executed or skipped.

`uptodate` does not itself run or skip a file-generating task. It only provides information so the build file can choose the execution branch.

## 2. Checking a Single File Pair with the uptodate Task

With one source file and one target file, use `srcfile` and `targetfile`:

```xml
<uptodate property="report.current"
          srcfile="src/report.xml"
          targetfile="build/report.html"/>
```

If `build/report.html` is newer than `src/report.xml`, Ant sets the `report.current` property. If the target file does not exist yet or the source is newer, the property is not set.

The result can be used to run a target conditionally:

```xml
<target name="check-report">
    <uptodate property="report.current"
              srcfile="src/report.xml"
              targetfile="build/report.html"/>
</target>

<target name="generate-report"
        depends="check-report"
        unless="report.current">
    <mkdir dir="build"/>
    <!-- Run the report generation tool here -->
    <xslt in="src/report.xml"
          out="build/report.html"
          style="config/report.xsl"/>
</target>

<target name="report" depends="generate-report"/>
```

When invoking the `report` target:

1. Ant runs `check-report`.
2. If the output is newer than the source, the `report.current` property is set.
3. The `generate-report` target is skipped because it has `unless="report.current"`.
4. If the output is stale or does not exist yet, the property is not set and the target regenerates the report.

`depends` is critical: the check target must run before the target that uses the property. Without a dependency or equivalent execution order, the report-generation target could be evaluated before the check result is produced.

## 3. Checking Multiple Source Files for One Output

An output often depends on more than one file. For example, an HTML report depends on XML data and an XSLT stylesheet. If only the XML is compared, changing the stylesheet may fail to trigger report regeneration.

The `uptodate` task supports the nested `srcfiles` element to check multiple source files against one target file:

```xml
<uptodate property="report.current"
          targetfile="build/report.html">
    <srcfiles dir="${basedir}">
        <include name="src/report.xml"/>
        <include name="config/report.xsl"/>
    </srcfiles>
</uptodate>
```

The property is set only when the target file is newer than all selected source files. If any source is newer than the output, the report needs to be regenerated.

The source set can be expanded using patterns:

```xml
<uptodate property="docs.current"
          targetfile="build/docs/index.html">
    <srcfiles dir="docs-src">
        <include name="**/*.xml"/>
        <include name="**/*.xsl"/>
        <include name="**/*.properties"/>
    </srcfiles>
</uptodate>
```

When using `srcfiles`, ensure the FileSet actually selects all inputs that affect the output. If templates, configuration files, or dependent resources are omitted, Ant may conclude the output is fresh even when the result no longer fully reflects the current sources.

If a task creates multiple independent outputs from multiple sources, consider using a mapper to map each source to its corresponding target file instead of comparing all sources against a single shared output.

## 4. Mapping Multiple Sources to Multiple Outputs with a Mapper

In some workflows, each source file produces a correspondingly named target file. For example, each XML file in `src/data` produces an HTML file in `build/data`.

`srcfiles` can be used together with `mapper`:

```xml
<uptodate property="data.outputs.current">
    <srcfiles dir="src/data">
        <include name="**/*.xml"/>
    </srcfiles>
    <mapper type="glob"
            from="*.xml"
            to="${basedir}/build/data/*.html"/>
</uptodate>
```

The mapper describes how to transform source file names into target file names. Ant checks the corresponding pairs; the property is set only when all mapped outputs exist and are newer than their corresponding sources.

For example, with source `customers.xml`, the mapper above generates the target path `build/data/customers.html`. For sources in subdirectories, relative path segments are preserved according to the mapper's rules.

When choosing a mapper:

- Use `glob` when the file name transformation follows a simple pattern.
- Use another appropriate mapper if extensions, prefixes, or more complex path structures need changing.
- Ensure the mapped destinations match the paths actually used by the file-generating task.
- Check edge cases where one source has no corresponding output or multiple sources affect a single output.

Not every transformation can be accurately expressed with a mapper. If a task creates an aggregate archive from multiple files, compare the entire source set against that archive rather than simulating a one-to-one mapping.

## 5. Using condition to Combine uptodate with Other Conditions

The `condition` task allows setting a property when a logical expression evaluates to true. Common nested conditions include:

- `and`: all child conditions must be true.
- `or`: at least one child condition is true.
- `not`: inverts the result of the child condition.
- `isset`: checks whether a property exists.
- `available`: checks whether a file, directory, class, or resource is available.
- `equals`: compares two values.
- `uptodate`: checks the time relationship between source files and target files.

Example of skipping report generation only when the source exists, the output is fresh, and the user did not request regeneration:

```xml
<target name="check-report">
    <condition property="report.skip">
        <and>
            <available file="src/report.xml" type="file"/>
            <uptodate srcfile="src/report.xml"
                      targetfile="build/report.html"/>
            <not>
                <isset property="force.report"/>
            </not>
        </and>
    </condition>
</target>

<target name="generate-report"
        depends="check-report"
        unless="report.skip">
    <mkdir dir="build"/>
    <xslt in="src/report.xml"
          out="build/report.html"
          style="config/report.xsl"/>
</target>
```

When the user invokes:

```bash
ant report
```

the check target evaluates the three conditions. If all three are true, `report.skip` is set and the report-generation step is skipped.

To force re-running:

```bash
ant -Dforce.report=true report
```

Because the `force.report` property exists, the `not/isset` condition is false; `report.skip` is not set and the report-generation target executes.

In the example above, if the stylesheet `config/report.xsl` also affects the output, it must be included in the freshness check. You can use the `uptodate` task with `srcfiles` in a dedicated check target, or use a condition covering the complete set of inputs. Do not check only the XML file and assume all other dependencies remain unchanged.

## 6. Combining Conditions with Properties and Target if/unless

A target's `if` and `unless` attributes check **whether a property exists**:

- `if="name"`: the target runs when property `name` is set.
- `unless="name"`: the target runs when property `name` is not set.

They do not evaluate the property's string value as a boolean expression. If a property has the value `false`, it still exists, and `if="name"` still allows the target to run.

Example:

```xml
<condition property="skip.tests">
    <and>
        <isset property="tests.completed"/>
        <equals arg1="${tests.completed}" arg2="true"/>
    </and>
</condition>

<target name="run-tests" unless="skip.tests">
    <!-- Run the unit test suite -->
</target>
```

In this example, the condition sets `skip.tests` only when the `tests.completed` property both exists and equals `true`. The `run-tests` target is skipped when the `skip.tests` property is set.

To check whether a property has a specific value, use `equals`. To check only whether a property has been defined, use `isset`. Do not use `if` or `unless` as string comparisons.

## 7. Complete Example for Incremental Documentation Generation

Suppose a project generates an aggregate HTML page from multiple XML files and a stylesheet. The `check-docs` target determines whether the documentation is already fresh; the `generate-docs` target runs only when needed.

```xml
<project name="incremental-docs" default="docs" basedir=".">
    <property name="docs.src" value="docs-src"/>
    <property name="docs.output" value="build/docs/index.html"/>
    <property name="docs.stylesheet" value="config/docs.xsl"/>

    <target name="check-docs">
        <uptodate property="docs.current"
                  targetfile="${docs.output}">
            <srcfiles dir="${basedir}">
                <include name="${docs.src}/**/*.xml"/>
                <include name="${docs.stylesheet}"/>
            </srcfiles>
        </uptodate>
    </target>

    <target name="generate-docs"
            depends="check-docs"
            unless="docs.current">
        <mkdir dir="build/docs"/>
        <xslt in="docs-src/index.xml"
              out="${docs.output}"
              style="${docs.stylesheet}"/>
        <echo message="Documentation regenerated."/>
    </target>

    <target name="docs" depends="generate-docs">
        <echo message="Documentation is ready: ${docs.output}"/>
    </target>
</project>
```

On the first run, `build/docs/index.html` does not exist yet, so Ant generates the documentation. On the next run, if the output is newer than all selected XML files and the stylesheet, the documentation-generation target is skipped.

When an XML file or stylesheet is modified, the comparison no longer holds and the documentation is regenerated. Other unchanged files do not cause the target to run an extra time separately; the entire source set is evaluated before deciding.

In the example, `xslt` takes `index.xml` as its primary input. If other XML files are also read by the stylesheet or documentation-generation step, they still belong in the freshness source set. The `uptodate` source set must accurately reflect the actual dependencies of the output-producing task.

## 8. Letting Tasks Handle Incremental Behavior When Supported

It is not always necessary to wrap a task with `uptodate`. Several Ant tasks already have their own incremental mechanisms.

Examples:

- `javac` compiles only the necessary source files based on class outputs and source state.
- `copy` can use `overwrite`, `preservelastmodified`, and selectors to control copying.
- `sync` synchronizes only necessary content between source and destination according to the task's policy.
- Some archive or resource creation tasks may have options to update or process only changed files.

For `javac`, let the compiler task manage source/class relationships rather than using a single `uptodate` property for the entire directory. A one-to-one mapper from `.java` to `.class` cannot adequately represent cases where a single source produces multiple classes, inner classes, generated sources, or cross-class dependencies.

Use `uptodate` when there is a clear output and dependencies can be reliably expressed. When a task already has appropriate incremental logic, prefer the task's native mechanism to avoid adding a check layer that might miss dependencies.

## 9. Timestamps, Dependencies, and Limitations of uptodate

`uptodate` primarily compares file modification times. It does not read contents to verify whether two files are identical or whether the output is logically correct.

This leads to several limitations:

- If source content changes while the timestamp is preserved or moved backward, the comparison may fail to detect the change.
- If the target file's timestamp is updated while its content is wrong or incomplete, Ant may still consider it newer than the source.
- If a dependency is not in the source set, changing that dependency does not trigger regeneration.
- If clocks across machines or filesystems have different timestamp resolution, results can be unpredictable at time boundaries.
- If an action depends on environment variables, build parameters, tool versions, or external data, comparing only source files may be insufficient.

For builds requiring high reliability, consider adding non-file dependencies to the decision mechanism. You can generate a stamp or metadata file containing tool versions, important parameters, and configuration fingerprints; when those values change, the output-generation step must re-run.

If you need to detect input changes by content rather than timestamp, use checksums or an appropriate fingerprinting mechanism. The `uptodate` task is not a content-integrity verification tool.

## 10. Managing Properties and Forcing Re-runs

Ant properties are normally immutable within a single project run: once a property is set, another task cannot overwrite its value.

Therefore:

- Do not pre-declare the `uptodate` result property with a default value.
- Use distinct property names for each check.
- Place the check step in a dependency that runs before the target using the result.
- Do not expect running the same target again within a single Ant invocation to clear or recompute an old property.
- Use a dedicated control property such as `force.report` to force re-running.

Command example:

```bash
ant -Dforce.report=true report
```

If a force mode needs to apply across multiple steps, a shared `force` property can be used and combined with `not/isset` in conditions. Standardize property names across build files, scripts, and CI.

Do not set `force=false` expecting `isset` to return false. The property still exists. If you need to inspect the value, use `equals` or a condition suited to the data type.

## 11. Handling Multiple Targets Depending on the Same Result

When multiple targets need the same incrementally generated file, centralize the check in a shared target:

```xml
<target name="check-schema">
    <uptodate property="schema.current"
              srcfile="schema/model.xml"
              targetfile="build/schema.json"/>
</target>

<target name="generate-schema"
        depends="check-schema"
        unless="schema.current">
    <!-- Generate schema.json -->
</target>

<target name="validate-data" depends="generate-schema">
    <!-- Use build/schema.json -->
</target>

<target name="package" depends="generate-schema">
    <!-- Package with schema.json -->
</target>

<target name="verify" depends="validate-data,package"/>
```

Ant executes a target only once per build invocation, even when multiple targets depend on it. Thus, `generate-schema` serves as a shared point ensuring the schema is created before steps that need it run.

Model dependencies according to actual relationships. If `package` needs the file generated by `generate-schema`, it should depend directly or indirectly on the generating target. Do not rely merely on the order targets are written in the build file.

## 12. Common Pitfalls

### Output is stale yet target is still skipped

Check whether the source set includes all files affecting the output, whether the mapper maps names and paths accurately, and whether the property was already set earlier.

### Output does not exist yet property is still set

Confirm that `targetfile` or paths produced by the mapper match the location where the task writes files. Check whether another file is inadvertently being used as the target.

### Stylesheet was edited yet documentation is not regenerated

The stylesheet was not included in `srcfiles`. Add all templates, configuration, and dependent data to the freshness comparison.

### Check target runs after the output-generating target

Add `depends` so the check step runs before the target with `if` or `unless`. Do not rely on declaration order in XML.

### Setting property to false yet target takes the wrong branch

`if` and `unless` check whether a property exists. Use `condition` and `equals` when you need to check a specific value.

### CI build skips a new input

Check how timestamps are handled on checkout or extraction, filesystem granularity, and files generated by earlier steps. When timestamps are unreliable, use checksums or input metadata.

### Using uptodate to replace an incremental compiler

A compiler can manage dependencies more complex than a single source/class pair. Let `javac` handle incremental compilation or use a build tool with full dependency tracking.

## 13. Usage Principles

- Use `uptodate` when source files, target files, and freshness rules can be clearly defined.
- For one source and one target, use `srcfile` and `targetfile`.
- For multiple sources producing one output, use `srcfiles` with `targetfile`.
- For multiple source/target pairs, use `srcfiles` and a mapper with accurate mapping.
- Store check results in dedicated properties and use `if` or `unless` on targets.
- Combine `uptodate` with `condition`, `and`, `or`, `not`, `available`, `isset`, or `equals` when decisions require multiple criteria.
- Include every file and parameter affecting the output in the dependency model.
- Use a task's built-in incremental mechanism when it models dependencies better.
- Use checksums or fingerprints when timestamps are not sufficiently reliable.
- Provide a force property so users and CI can request output regeneration.

`uptodate` helps Ant recognize which outputs are fresh relative to inputs by timestamp. `condition` allows combining that result with other conditions, while `if` and `unless` select targets to execute. When dependencies are fully declared, target ordering is clear, and a force-rerun mechanism is available, incremental builds can save time while keeping outputs synchronized with sources.
