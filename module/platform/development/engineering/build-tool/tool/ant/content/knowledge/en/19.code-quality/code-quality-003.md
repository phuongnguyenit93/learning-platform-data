# Static Analysis with PMD and SpotBugs

Static analysis is the inspection of source code or bytecode without executing the application under typical runtime scenarios. Analysis tools look for patterns likely to cause bugs, reduce maintainability, create security risks, or lead to unintended behavior. With Apache Ant, these tools can be integrated as dedicated targets in `build.xml`, automatically generate reports, and set conditions to halt the build when critical issues are detected.

PMD and SpotBugs complement each other. PMD primarily analyzes Java source code and syntax structures to find issues with coding practices, design, and maintainability. SpotBugs analyzes compiled bytecode to find potential bug patterns in control flow, data flow, null handling, resources, concurrency, and Java APIs. Running both examines code from two different perspectives.

## 1. How Does Static Analysis Differ from Compilation and Testing?

Steps in the software quality workflow answer different questions:

| Activity | Input | Goal |
|---|---|---|
| Compilation | Source code | Check syntax, types, and produce bytecode |
| Testing | Running program | Verify behavior in specific scenarios |
| Static analysis | Source code or bytecode | Detect suspicious code patterns without executing full business flows |
| Manual review | Source code, design, and context | Evaluate correctness, readability, architecture, and product requirements |

For example, the compiler may accept code that creates an `InputStream` without closing the stream along every execution path. Unit tests might not exercise the branch that leaks the resource. A static analysis tool can recognize the suspicious resource-handling pattern and flag the location for review.

Static analysis results are warnings based on rules or heuristics. A warning does not automatically prove the application has a bug; developers must read the context, assess impact, and decide whether to fix or exclude it with justification.

## 2. At Which Layer Do PMD and SpotBugs Operate?

### PMD: Source Code Analysis

PMD reads source code, parses its syntax structure, and applies rules. Rules can detect issues such as:

- Unnecessary variables or fields, unused code.
- Empty `catch` blocks or meaningless exception handling.
- Complex conditional statements, duplicate code, or hard-to-understand structures.
- Error-prone or inefficient API usage.
- Naming conventions, class organization, and design rules.

PMD also includes CPD (Copy/Paste Detector) to find duplicated code blocks. CPD is a related tool with a different focus from standard PMD rules.

### SpotBugs: Bytecode Analysis

SpotBugs reads compiled `.class` files or JARs. It detects bug patterns based on bytecode analysis, dataflow analysis, and heuristics. For example:

- Execution paths that may dereference a null reference.
- Mutable objects or static fields shared in suspicious ways.
- Resources or streams that may not be released.
- Comparing strings or objects with inappropriate operators.
- Error-prone exception, serialization, concurrency, or API patterns.

SpotBugs requires compiled bytecode to analyze. It may also require an auxiliary classpath containing dependencies referenced by the analyzed classes that are not themselves targets of inspection.

### Quick Comparison

| Criterion | PMD | SpotBugs |
|---|---|---|
| Primary input | `.java` source code | `.class` bytecode, class directories, or JARs |
| Analysis method | Syntax structure and rules on source | Bug patterns on bytecode, dataflow and control-flow analysis |
| Focus | Code quality, maintainability, certain coding mistakes | Bug patterns likely to cause runtime defects |
| Requires prior compilation? | Not mandatory for basic rules; auxiliary classpath improves type resolution | Yes, requires compiled bytecode |
| Configuration | XML rulesets, source selection, language version | Effort, report level, include/exclude filters, auxiliary classpath |
| Output | Text, XML, HTML, and other formats depending on version | XML, HTML, text, SARIF, and formats supported by version |

Do not use one tool to completely replace the other. Both can catch some overlapping issues, but their viewpoints and rule sets differ.

## 3. Preparing Tools and Project Structure

The examples below assume an Ant project with the following structure:

```text
inventory-app/
├── build.xml
├── config/
│   └── pmd-ruleset.xml
├── src/
│   └── main/java/
├── lib/
│   └── third-party.jar
├── tools/
│   ├── pmd/
│   │   └── lib/
│   └── spotbugs/
│       └── lib/
│           └── spotbugs-ant.jar
└── build/
    ├── classes/
    └── reports/
```

PMD and SpotBugs can be installed outside the repository, with `build.xml` referencing installation directories via properties or environment variables. If the organization stores tools under `tools`, document the version and download source so all machines use the same toolset.

Before configuring Ant:

1. Select PMD and SpotBugs versions compatible with the build environment's JDK.
2. Download binary distributions from official release sources.
3. Identify the library directory of each tool.
4. For PMD 7, ensure the `pmd-ant` module is on the classpath used to register the Ant task; starting with PMD 7, the Ant task was split into a separate module.
5. For SpotBugs, use the `spotbugs-ant.jar` distributed with the exact SpotBugs version installed.

Do not mix an Ant task JAR from one version with core libraries from another version. In particular, SpotBugs documentation recommends using the Ant task JAR from the matching SpotBugs release.

## 4. Registering the Ant Task for PMD

Ant needs to know which Java class maps to the `pmd` task name and which libraries are required to load that class. This is declared using `<taskdef>`.

```xml
<property name="pmd.home" location="tools/pmd"/>

<path id="pmd.classpath">
    <fileset dir="${pmd.home}/lib">
        <include name="*.jar"/>
    </fileset>
</path>

<taskdef name="pmd"
         classname="net.sourceforge.pmd.ant.PMDTask"
         classpathref="pmd.classpath"/>
```

`pmd.home` points to the extracted PMD directory. The `pmd.classpath` path gathers the JARs in the distribution's `lib` directory. With PMD 7, ensure that classpath includes the `pmd-ant` module and its required dependencies.

You can register the task by specifying a nested `<classpath>` directly inside `<taskdef>`, though creating a separate Path is more convenient for reuse or classpath troubleshooting.

## 5. Creating a Ruleset for PMD

PMD uses an XML ruleset to specify which rules to run. Keep the project's ruleset in the repository so every developer and CI job enforces the same policy.

Example `config/pmd-ruleset.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ruleset name="Inventory Application Rules"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://pmd.sourceforge.net/ruleset/2.0.0
                             https://pmd.sourceforge.io/ruleset_2_0_0.xsd">
    <description>
        Rules used by the Inventory Application build.
    </description>

    <rule ref="category/java/bestpractices.xml"/>
    <rule ref="category/java/errorprone.xml"/>
    <rule ref="category/java/performance.xml"/>
</ruleset>
```

This example references built-in PMD rule categories. In real projects, you can select individual rules instead of enabling entire categories. Start with a suitable set of rules, then tune based on code quality, Java version, and the warning volume the team can handle.

PMD 7 introduces changes to rules, module structure, and certain APIs compared to PMD 6. When upgrading major versions, read the migration guide and review existing rulesets; do not assume all old rules still exist or behave identically.

## 6. Running PMD in an Ant Target

After registering the task and creating the ruleset, you can add a `pmd` target:

```xml
<property name="src.dir" location="src/main/java"/>
<property name="reports.dir" location="build/reports"/>

<target name="pmd">
    <mkdir dir="${reports.dir}"/>

    <pmd rulesetfiles="config/pmd-ruleset.xml"
         encoding="UTF-8"
         cacheLocation="build/pmd.cache"
         failOnError="true"
         failOnRuleViolation="false">
        <sourceLanguage name="java" version="17"/>
        <formatter type="html"
                   toFile="${reports.dir}/pmd.html"/>
        <formatter type="xml"
                   toFile="${reports.dir}/pmd.xml"/>
        <fileset dir="${src.dir}">
            <include name="**/*.java"/>
            <exclude name="**/generated/**"/>
        </fileset>
    </pmd>
</target>
```

Explanation of attributes and elements:

- `rulesetfiles` specifies one or more rulesets. Nested `<ruleset>` elements can be used instead.
- `encoding` is the charset used to read source files.
- `cacheLocation` enables incremental analysis via a cache file; subsequent runs can analyze faster if sources are unchanged.
- `failOnError` determines whether the build fails if the analysis process itself encounters an error.
- `failOnRuleViolation` determines whether the build fails when PMD finds rule violations.
- `sourceLanguage` declares the Java version matching the project's source code.
- `formatter` specifies the report format and output path. Multiple formatters can be declared.
- `fileset` selects the `.java` files to analyze.

The example sets `failOnRuleViolation="false"` so the initial phase only collects reports. Once the team agrees on rules and addresses the baseline, it can be switched to `true` to use PMD as a quality gate.

If certain rules require type resolution, you can pass `auxclasspath` containing compiled class directories and project dependencies:

```xml
<pmd rulesetfiles="config/pmd-ruleset.xml">
    <auxclasspath>
        <pathelement location="build/classes"/>
        <path refid="compile.classpath"/>
    </auxclasspath>
    <fileset dir="src/main/java">
        <include name="**/*.java"/>
    </fileset>
</pmd>
```

The auxiliary classpath helps PMD resolve types and execute rules that rely on that information. The path contents must match the actual dependencies of the analyzed source code.

## 7. Registering the Ant Task for SpotBugs

SpotBugs requires compiled bytecode. After installing SpotBugs, register the Ant task using the `tasks.properties` resource inside `spotbugs-ant.jar`:

```xml
<property name="spotbugs.home" location="tools/spotbugs"/>

<taskdef resource="edu/umd/cs/findbugs/anttask/tasks.properties"
         classpath="${spotbugs.home}/lib/spotbugs-ant.jar"/>
```

The task is registered under the name `spotbugs`. The Ant task JAR must belong to the same SpotBugs release that `spotbugs.home` points to. Do not pull a standalone `spotbugs-ant.jar` from a different version.

If the task is not found, verify the `spotbugs-ant.jar` file, classpath, and SpotBugs version before inspecting the target configuration.

## 8. Running SpotBugs on Bytecode

Example SpotBugs target analyzing the `build/classes` directory:

```xml
<target name="spotbugs" depends="compile">
    <mkdir dir="${reports.dir}"/>

    <spotbugs home="${spotbugs.home}"
              output="html"
              outputFile="${reports.dir}/spotbugs.html"
              effort="default"
              reportLevel="medium"
              failOnError="true">
        <class location="build/classes"/>
        <auxClasspath>
            <path refid="compile.classpath"/>
        </auxClasspath>
        <sourcePath path="src/main/java"/>
    </spotbugs>
</target>
```

Key parts:

- `home` is the SpotBugs installation directory.
- `output` chooses the report format; for example, `html`.
- `outputFile` is the report path.
- `effort` adjusts analysis thoroughness, typically `min`, `default`, or `max` depending on version.
- `reportLevel` sets the confidence/priority threshold for reported bugs.
- `<class location="..."/>` specifies the class directory, JAR, ZIP, or class file to analyze.
- `<auxClasspath>` contains dependencies referenced by the bytecode that are not primary analysis targets.
- `<sourcePath>` points to the corresponding source code so reports can display better file and line information.

The `spotbugs` target depends on `compile`, so bytecode is produced before SpotBugs runs. If the project has multiple output directories or modules, declare the corresponding class locations.

## 9. SpotBugs Auxiliary Classpath and Source Path

These elements are often confused:

| Configuration | What Is It Used For? |
|---|---|
| `<class location="..."/>` | Specifies the bytecode to be analyzed |
| `<auxClasspath>` | Provides classes/JARs referenced by bytecode that are not analysis targets |
| `<sourcePath>` | Provides matching source code so reports have accurate source location info |

For example, an application with `build/classes` and a dependency `lib/database-driver.jar`:

```xml
<spotbugs home="${spotbugs.home}" output="xml"
          outputFile="${reports.dir}/spotbugs.xml">
    <class location="build/classes"/>
    <auxClasspath>
        <pathelement location="lib/database-driver.jar"/>
    </auxClasspath>
    <sourcePath path="src/main/java"/>
</spotbugs>
```

If the auxiliary classpath lacks dependencies, SpotBugs may report missing classes or lose precision in certain analyses. Do not suppress error messages just to keep the report clean; add the proper dependencies or identify explicitly which classes cannot be resolved.

## 10. Combining PMD and SpotBugs in the Same Buildfile

A buildfile can declare both tools and run them via a shared target:

```xml
<project name="static-analysis-demo" default="analyze" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="reports.dir" location="build/reports"/>
    <property name="pmd.home" location="tools/pmd"/>
    <property name="spotbugs.home" location="tools/spotbugs"/>

    <path id="compile.classpath">
        <fileset dir="lib" includes="*.jar"/>
    </path>

    <path id="pmd.classpath">
        <fileset dir="${pmd.home}/lib" includes="*.jar"/>
    </path>
    <taskdef name="pmd"
             classname="net.sourceforge.pmd.ant.PMDTask"
             classpathref="pmd.classpath"/>

    <taskdef resource="edu/umd/cs/findbugs/anttask/tasks.properties"
             classpath="${spotbugs.home}/lib/spotbugs-ant.jar"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

    <target name="pmd" depends="compile">
        <mkdir dir="${reports.dir}"/>
        <pmd rulesetfiles="config/pmd-ruleset.xml"
             encoding="UTF-8"
             cacheLocation="build/pmd.cache"
             failOnError="true"
             failOnRuleViolation="false">
            <sourceLanguage name="java" version="17"/>
            <formatter type="html" toFile="${reports.dir}/pmd.html"/>
            <fileset dir="${src.dir}">
                <include name="**/*.java"/>
                <exclude name="**/generated/**"/>
            </fileset>
        </pmd>
    </target>

    <target name="spotbugs" depends="compile">
        <mkdir dir="${reports.dir}"/>
        <spotbugs home="${spotbugs.home}"
                  output="html"
                  outputFile="${reports.dir}/spotbugs.html"
                  effort="default"
                  reportLevel="medium"
                  failOnError="true">
            <class location="${classes.dir}"/>
            <auxClasspath>
                <path refid="compile.classpath"/>
            </auxClasspath>
            <sourcePath path="${src.dir}"/>
        </spotbugs>
    </target>

    <target name="analyze" depends="pmd,spotbugs">
        <echo message="Static analysis reports are in ${reports.dir}"/>
    </target>

</project>
```

Run both tools:

```sh
ant analyze
```

Or run individually:

```sh
ant pmd
ant spotbugs
```

The `analyze` target depends on both `pmd` and `spotbugs`. Both analysis targets depend on `compile`, so Ant runs compilation first. HTML reports are stored in `build/reports`.

This is a structural example. Paths `tools/pmd`, `tools/spotbugs`, source level, dependencies, and classpath configuration must be replaced with the project's actual locations and versions.

## 11. Reports and How to Read Results

PMD and SpotBugs can generate reports in multiple formats. HTML is suited for direct human reading; XML is suited for automated processing, archival, or transformation; SARIF integrates with platforms supporting the standard analysis result interchange format.

| Format | Use Case |
|---|---|
| HTML | View in a browser, read descriptions and warning locations |
| XML | Store structured results, process with scripts or reporting tools |
| Text | Quick inspection in terminal or CI logs |
| SARIF | Exchange static analysis results with SARIF-compatible platforms; verify the tool version supports this format |

When reading a finding, examine:

1. Rule name or bug pattern.
2. Reported file, class, method, and line.
3. Priority or confidence level.
4. Description of why the tool suspects an issue.
5. Dataflow path or conditions leading to the warning, if provided by the report.
6. Reproducibility and real impact in the application.

Do not judge solely by warning count. A single high-confidence finding affecting critical data or resources may warrant immediate attention ahead of dozens of minor style warnings.

## 12. Using Analysis Results as a Quality Gate

A quality gate is a condition allowing the build to continue. You can start in report-only mode, then gradually raise enforcement once the team understands the rules and handles the existing baseline.

### PMD: Failing the Build on Rule Violations

In the PMD task, you can enable:

```xml
<pmd rulesetfiles="config/pmd-ruleset.xml"
     failOnError="true"
     failOnRuleViolation="true">
    <formatter type="xml" toFile="build/reports/pmd.xml"/>
    <fileset dir="src/main/java">
        <include name="**/*.java"/>
    </fileset>
</pmd>
```

`failOnError` controls errors while running analysis; `failOnRuleViolation` controls failing when rule violations exist. These two attributes address different situations.

PMD can also cap the allowed number of violations using `maxRuleViolations` in supported versions. Check your version's documentation if adopting a count-based policy.

### SpotBugs: Failing the Build on Warnings

The SpotBugs Ant task can set a property when warnings are found. Example:

```xml
<spotbugs home="${spotbugs.home}"
          output="xml"
          outputFile="build/reports/spotbugs.xml"
          effort="max"
          reportLevel="medium"
          failOnError="true"
          warningsProperty="spotbugs.warnings">
    <class location="build/classes"/>
    <auxClasspath>
        <path refid="compile.classpath"/>
    </auxClasspath>
</spotbugs>

<fail if="spotbugs.warnings"
      message="SpotBugs found warnings; inspect build/reports/spotbugs.xml"/>
```

`failOnError` fails the build when the tool itself encounters an execution error; `warningsProperty` indicates that warnings were found. The `<fail>` task turns that property into a quality gate. To block only a specific subset of bugs, configure an appropriate filter instead of blocking all warnings right away.

### Do Not Enable an Overly Strict Gate on Day One

On a legacy codebase, a broad ruleset can produce many findings. Turning on full blocking immediately can force the team to address a huge backlog before normal builds work again.

A practical roadmap:

1. Run report-only to understand the volume and types of findings.
2. Identify true positives, false positives, and valid exceptions.
3. Fix high-risk issues first.
4. Maintain a baseline or filter for legacy findings to be addressed incrementally.
5. Fail the build on new findings or critical findings.
6. Expand rulesets and quality gates in phases.

The goal is to prevent new problems from entering the codebase without breaking the team's ability to build and develop.

## 13. Controlled Warning Suppression

Sometimes a finding cannot be fixed immediately or is a false positive due to context the tool does not understand. You can suppress it, provided the reason is clearly documented and the scope is limited.

### PMD Suppression

PMD supports the default `NOPMD` marker:

```java
String raw = readLegacyValue(); // NOPMD - preserve compatibility with legacy data format
```

You can configure a different marker in the PMD task using the `suppressMarker` attribute. Do not add `NOPMD` for an entire file or class when only a single line needs an exception.

### SpotBugs Suppression

SpotBugs supports the `@SuppressFBWarnings` annotation from the corresponding annotations artifact:

```java
import edu.umd.cs.findbugs.annotations.SuppressFBWarnings;

public class LegacyAdapter {

    @SuppressFBWarnings(
        value = "EI_EXPOSE_REP",
        justification = "This API preserves backward-compatible behavior for legacy clients."
    )
    public byte[] rawData() {
        return data;
    }
}
```

The bug pattern name in `value` must match the SpotBugs finding code. Annotations should only be used after reading the finding and verifying why the specific case is acceptable.

SpotBugs also supports XML include/exclude filters to control which bugs are reported. Example filter excluding generated classes:

```xml
<FindBugsFilter>
    <Match>
        <Class name="com.example.generated.*"/>
    </Match>
</FindBugsFilter>
```

Then reference the filter file using the `excludeFilter` attribute on the SpotBugs task. Do not exclude broad packages just to lower warning counts; that can mask real defects.

## 14. PMD and SpotBugs in CI

When integrating into CI, run analysis on the same JDK and tool versions as the development environment. Rulesets, filters, Ant configurations, and tool versions should be managed in the repository or pinned in the build configuration.

A simple pipeline can run:

```sh
ant clean compile
ant analyze
```

CI should preserve reports even when the quality gate fails so the team can inspect the root cause. Configure artifact retention for:

```text
build/reports/pmd.html
build/reports/pmd.xml
build/reports/spotbugs.html
build/reports/spotbugs.xml
```

Notes for running in CI:

- Use pinned PMD/SpotBugs versions rather than downloading `latest` uncontrollably.
- Ensure `compile` finishes before SpotBugs runs.
- Provide a complete auxiliary classpath to minimize missing classes and improve accuracy.
- Retain reports when builds fail so investigation data is available.
- Distinguish configuration or tool execution failures from findings in source code.
- Avoid generating reports or caches inside source directories where they might accidentally be committed.
- If using a baseline, review baseline updates; do not automatically add all new findings to an ignore list.

## 15. Performance and Incremental Analysis

PMD can use a cache via `cacheLocation` to avoid re-analyzing unchanged files. This reduces runtime on large projects. When source code, rulesets, or PMD versions change, understand how your PMD version handles caching and clear the cache when investigating inconsistent results.

SpotBugs can consume significant time and memory on large programs. The `effort` attribute affects analysis depth and cost:

| Effort | General Meaning |
|---|---|
| `min` | Reduces cost and skips some deeper analyses |
| `default` | Commonly used balanced level |
| `max` | Runs additional analyses that can take more time and memory |

If SpotBugs runs slowly or runs out of memory, consider increasing the heap for the tool process via appropriate JVM settings, narrowing the scope of analyzed bytecode, or adjusting effort. Do not lower effort just to make findings disappear without understanding the impact on coverage.

## 16. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ant reports `pmd` task not found | `PMDTask` not registered or JAR missing from classpath | Check `taskdef`, `pmd.classpath`, and the `pmd-ant` module when using PMD 7 |
| PMD reports ruleset error or rule not found | Ruleset uses rule/category names absent in installed PMD version | Check ruleset path, migration guide, and rule reference for the exact version |
| PMD reports Java syntax parse error | `sourceLanguage` mismatches source version or PMD does not support that syntax | Declare the right Java version and use a PMD version supporting the source language |
| PMD reports missing types or shallow rule analysis | Auxiliary classpath lacks compiled output and compile dependencies | Add class directory and required dependencies to `auxclasspath` |
| SpotBugs has no classes to analyze | Compile target has not run or `class location` is wrong | Set `depends="compile"` and check input directory/JAR |
| SpotBugs reports missing classes | Auxiliary classpath missing dependencies | Add JARs/directories containing referenced classes to `<auxClasspath>` |
| SpotBugs does not show clear source locations | `sourcePath` not configured or source mismatches bytecode | Point `sourcePath` to the exact compiled source directory |
| SpotBugs Ant task fails to load | `spotbugs-ant.jar` missing from classpath or version mismatch | Use the task JAR from the exact SpotBugs release and check `taskdef resource` |
| HTML report not generated | Report directory does not exist or wrong path | Create directory with `<mkdir>` and check `outputFile`/formatter |
| Build fails when only wanting reports | Quality gate is enabled or tool hit an execution error | Distinguish PMD `failOnRuleViolation` from PMD/SpotBugs `failOnError` and configure as intended |
| Too many findings | Broad ruleset, old baseline, or overly large source scope | Select suitable rules, triage findings, and manage baseline carefully |
| SpotBugs runs too slowly or out of memory | Analyzing large bytecode or high effort | Check scope, heap, auxiliary classpath, and effort level |

## 17. Checklist for Implementing PMD and SpotBugs

- [ ] Selected PMD and SpotBugs versions compatible with JDK and Ant.
- [ ] PMD Ant task and `pmd-ant` module included in `taskdef` classpath.
- [ ] SpotBugs Ant task uses `spotbugs-ant.jar` from the matching SpotBugs distribution.
- [ ] PMD ruleset stored in the repository with appropriate rules selected.
- [ ] `sourceLanguage` matches the source code's Java version.
- [ ] PMD configured with source fileset and auxiliary classpath when rules require type resolution.
- [ ] SpotBugs runs after compile and analyzes the proper class directory or JAR.
- [ ] SpotBugs auxiliary classpath and source path declared properly.
- [ ] HTML/XML reports saved to a dedicated build directory.
- [ ] Tool execution errors distinguished from rule/bug pattern violations.
- [ ] Suppressions have narrow scope and documented justification.
- [ ] Quality gate implemented according to project baseline and risk tolerance.
- [ ] CI preserves reports on analysis failure and uses pinned tool versions.

PMD and SpotBugs automate quality checks within an Ant workflow. PMD focuses on source code and coding practices; SpotBugs analyzes bytecode to detect bug patterns. When inputs, classpaths, rulesets, reports, and quality gates are configured properly, the team can catch issues early and monitor code quality across every build.

## References

- [PMD — Ant Task Usage](https://docs.pmd-code.org/pmd-doc-7.28.0/pmd_userdocs_tools_ant.html)
- [PMD — Installation and CLI Usage](https://docs.pmd-code.org/latest/pmd_userdocs_installation.html)
- [SpotBugs — Using the Ant Task](https://spotbugs.readthedocs.io/en/latest/ant.html)
- [SpotBugs — Command-line Options and Reports](https://spotbugs.readthedocs.io/en/latest/running.html)