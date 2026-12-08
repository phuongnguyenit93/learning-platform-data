# Setting Quality Thresholds and Propagating Check Failures to Build Outcomes

## 1. Quality Gates in an Ant Workflow

A build needs more than just successful compilation. Before packaging or releasing, a project may also need to check formatting rules, potential bugs, test results, code coverage, and other technical criteria.

A **quality gate** is a measurable condition that determines whether a build may proceed or must fail. For example:

- No Checkstyle errors allowed.
- All unit tests must pass.
- Line coverage must reach at least 80%.
- No high-severity static analysis errors allowed.
- Dependency check tools must confirm no banned libraries are present.

Ant orchestrates these steps using targets and dependencies between targets. Specialized tools perform the analysis, while Ant is responsible for receiving results, deciding whether to continue, and returning the appropriate exit code to the terminal or CI.

Common flow:

```text
compile
   |
   v
test -----------+
   |            |
   v            v
static analysis |
   |            |
   v            |
coverage check  |
   |            |
   +------v-----+
          |
          v
       verify
          |
          v
       package
          |
          v
       release
```

A quality gate must clearly answer three questions:

1. **What is being measured?** For example, error count, severity level, or coverage ratio.
2. **What is the passing threshold?** For example, zero Error-level violations or at least 80% line coverage.
3. **What happens when it is not met?** Write a report, set a failure property, halt the target, or return a non-zero exit code.

If you only generate reports without turning results into a build failure, CI may still report success even though quality does not meet requirements.

## 2. Choosing Measurable Quality Thresholds

Not every warning needs to fail the build. Before configuring, classify criteria by impact.

| Check Group | Example Criterion | Typical Behavior |
|---|---|---|
| Formatting and conventions | No violations of mandatory rules | Can fail the build |
| Static analysis | No critical or new errors | Block by severity or baseline |
| Unit tests | No test failures or errors | Fail the build |
| Coverage | Line coverage at least 80%, branch coverage at least 70% | Fail if below threshold |
| Dependencies | No banned dependencies or vulnerabilities above threshold | Block per project policy |
| Informational warnings | Known technical debt, non-blocking warnings | Write report, track separately |

Thresholds must suit the project's purpose. A library used in critical systems may require high coverage and strict checks. A project taking over legacy code might start by blocking new or high-severity errors, then raise thresholds in phases.

Useful principles:

- Clearly define which severities are build-blocking errors and which are warnings only.
- Use concrete numeric or percentage thresholds, avoiding vague criteria like "coverage should be good."
- Do not lower thresholds just to turn the current build green without a documented reason.
- When raising thresholds, ensure reports and input data are stable enough for the team to explain changes.
- For legacy projects with many violations, consider a baseline to block new or severe violations before requiring full historical remediation.

## 3. Separating Check, Report, and Failure Decision Steps

A quality target typically consists of three parts:

1. Run the check tool.
2. Write reports for investigation.
3. Convert failing results into an Ant build failure.

General example:

```xml
<target name="quality-check">
    <mkdir dir="build/reports"/>

    <!-- Run check tool here and write reports -->

    <fail if="quality.failed"
          message="Quality gate failed. See build/reports for details."/>
</target>
```

The `fail` task fails the target when the `if` condition holds. When Ant encounters a build error, the Ant process exits with a non-zero exit code. CI can use this exit code to mark the job as failed.

The `quality.failed` property must be set by the check step when violations are detected. If a tool only prints warnings to the console without providing an exit code, property, or structured report, Ant cannot automatically infer that the quality gate failed.

Use XML, JSON, or other machine-readable reports when automated processing is needed. Do not parse human-readable log text by searching for message strings that can change between versions.

## 4. Blocking the Build with Checkstyle

Checkstyle checks Java code against a ruleset declared in a configuration file. Rules can govern naming, imports, line length, code structure, Javadoc, and many other standards.

A ruleset lives in `config/checkstyle.xml`. A partial configuration example can set the severity level for violations:

```xml
<module name="Checker">
    <property name="severity" value="error"/>

    <module name="TreeWalker">
        <module name="AvoidInlineConditionals"/>
        <module name="UnusedImports"/>
    </module>
</module>
```

The Checkstyle Ant task is provided by the Checkstyle library, so you must put the corresponding JAR on the classpath and register the task via `taskdef`. Example:

```xml
<taskdef name="checkstyle"
         classname="com.puppycrawl.tools.checkstyle.ant.CheckstyleAntTask"
         classpath="lib/checkstyle-all.jar"/>

<target name="checkstyle">
    <mkdir dir="build/reports"/>

    <checkstyle config="config/checkstyle.xml"
                failOnViolation="true">
        <fileset dir="src/main/java">
            <include name="**/*.java"/>
        </fileset>
        <formatter type="xml"
                   toFile="build/reports/checkstyle.xml"/>
    </checkstyle>
</target>
```

In this example:

- `config` specifies the ruleset.
- `fileset` selects the Java files to check.
- `formatter` creates an XML report.
- `failOnViolation="true"` tells the task to fail the build when violations are detected.

With this configuration, the quality gate threshold is zero accepted violations reported by Checkstyle. To block only a subset of errors, configure severity, filters, or suppressions according to the policy of your Checkstyle version. Do not assume every warning carries equal impact.

If you want to collect reports first and decide in a separate target, you can configure the task not to stop immediately on violations and use the property/report mechanism supported by that task version. Check the documentation for the exact installed Checkstyle version before relying on that property name. The simplest way to block immediately is `failOnViolation="true"`.

## 5. Setting Coverage Thresholds with JaCoCo

Code coverage indicates how much code was executed during a test run. JaCoCo can measure several counter types such as instruction, line, branch, method, and class.

JaCoCo's `check` Ant task lets you set minimum thresholds and fail the build if rules are not met. Example:

```xml
<project name="sample" xmlns:jacoco="antlib:org.jacoco.ant">
    <taskdef uri="antlib:org.jacoco.ant"
             resource="org/jacoco/ant/antlib.xml"
             classpath="lib/jacocoant.jar"/>

    <target name="coverage-check" depends="coverage-report">
        <jacoco:check>
            <rule element="BUNDLE">
                <limit counter="LINE"
                       value="COVEREDRATIO"
                       minimum="0.80"/>
                <limit counter="BRANCH"
                       value="COVEREDRATIO"
                       minimum="0.70"/>
            </rule>
        </jacoco:check>
    </target>
</project>
```

The example sets two limits:

- Minimum line coverage of 0.80, equivalent to 80%.
- Minimum branch coverage of 0.70, equivalent to 70%.

JaCoCo needs execution data from executed tests and analyzes the exact class files. Therefore, the targets that produce coverage data and reports must run before `coverage-check`. The name `coverage-report` in the example represents the project target that generated the data/report; replace it with your build's actual target.

Rules can apply at the bundle, package, class, or source file scope depending on requirements and JaCoCo configuration capabilities. Choose a scope meaningful to the project. A single bundle-wide threshold can mask a critical package with low coverage.

High coverage does not mean bug-free code. Coverage only shows that code executed; it does not prove assertions thoroughly check results or that all edge cases are handled.

## 6. Propagating Unit Test Failures to Ant Build Outcomes

Ant provides the `junit` task to run JUnit tests. You can use `failureproperty` and `errorproperty` to record test outcomes and explicitly fail the target after reports are generated.

Example:

```xml
<path id="test.classpath">
    <pathelement location="build/classes"/>
    <pathelement location="build/test-classes"/>
    <pathelement location="lib/junit.jar"/>
</path>

<target name="test">
    <mkdir dir="build/test-results"/>

    <junit fork="true"
           haltonfailure="false"
           haltonerror="false"
           failureproperty="tests.failed"
           errorproperty="tests.error">
        <classpath refid="test.classpath"/>
        <formatter type="plain"/>
        <batchtest todir="build/test-results">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>

    <fail if="tests.failed"
          message="Unit tests failed. See build/test-results."/>

    <fail if="tests.error"
          message="Unit tests had execution errors. See build/test-results."/>
</target>
```

`haltonfailure="false"` and `haltonerror="false"` allow the task to finish collecting results instead of stopping on the first failure. When assertion failures or test errors occur, the corresponding properties are set. The two `fail` tasks afterward turn those outcomes into build failures.

The classpath must include application classes, test classes, and the JUnit library matching the Ant/JUnit version in use. Real projects may need additional test dependencies.

If you want to stop immediately when tests fail, you can use the task's halt attributes. However, when you need to guarantee reports finish writing before the build stops, the property pattern combined with `fail` after the task is easier to control.

## 7. Capturing Exit Codes from External Tools

Many analysis or checking tools are invoked via separate executables. The Ant `<exec>` task has two important attributes:

- `failonerror`: determines whether Ant fails immediately when the program returns a non-zero exit code.
- `resultproperty`: stores the program's exit code in an Ant property.

Ant can capture the exit code first, then decide using `condition` and `fail`:

```xml
<target name="external-quality-check">
    <exec executable="quality-tool"
          failonerror="false"
          resultproperty="quality.exit">
        <arg value="--config"/>
        <arg value="config/quality.yml"/>
        <arg value="--report"/>
        <arg value="build/reports/quality.json"/>
    </exec>

    <condition property="quality.failed">
        <not>
            <equals arg1="${quality.exit}" arg2="0"/>
        </not>
    </condition>

    <fail if="quality.failed"
          message="External quality tool returned ${quality.exit}."/>
</target>
```

How it works:

1. Ant invokes the program with the declared arguments.
2. `resultproperty` saves the exit code.
3. `condition` sets `quality.failed` if the exit code is non-zero.
4. `fail` fails the target when that property is set.

If the tool uses non-zero exit codes for configuration errors, execution errors, and quality gate violations alike, the build will block in all cases. This is usually appropriate because quality cannot be confirmed when the tool fails to run cleanly. If you need to distinguish violations from infrastructure failures, use the exit code conventions and reports provided by the tool itself.

`exec` does not parse the tool's argument syntax by itself. Each `<arg>` is a separate argument, avoiding shell quoting and command splitting issues. The executable path must fit the operating system or be explicitly configured in the CI environment.

## 8. Using fail to Enforce Conditional Quality Gates

The `fail` task is the general mechanism for converting an unmet condition into a build failure. It can be used directly:

```xml
<target name="check-required-config">
    <available file="config/release.properties"
               type="file"
               property="release.config.available"/>

    <fail unless="release.config.available"
          message="Missing required release configuration."/>
</target>
```

In this example, if the configuration file does not exist, the property is not set and `fail` fails the target.

You can combine other conditions to create more complex rules. For example, allow packaging only if a release version was passed and the output directory exists:

```xml
<target name="validate-release-inputs">
    <available file="build"
               type="dir"
               property="build.dir.available"/>

    <fail unless="build.dir.available"
          message="Build output directory is missing."/>

    <fail unless="release.version"
          message="Set release.version before packaging."/>
</target>
```

Here `release.version` must be supplied from a properties file, `-Drelease.version=...`, or an earlier configuration step. `fail` checks whether the property exists; if you need to check for a non-empty value or version format, add appropriate conditions or validation tasks.

## 9. Grouping Checks into the verify Target

To prevent users from accidentally packaging while bypassing quality gates, put mandatory steps into an aggregate target like `verify`, then make release targets depend on it.

Structural example:

```xml
<target name="compile">
    <!-- Compile source code -->
</target>

<target name="test" depends="compile">
    <!-- Run unit tests and fail when tests do not pass -->
</target>

<target name="checkstyle" depends="compile">
    <!-- Analyze code and fail when blocking violations exist -->
</target>

<target name="coverage-check" depends="test">
    <!-- Check coverage thresholds -->
</target>

<target name="verify"
        depends="test,checkstyle,coverage-check">
    <echo message="All verification gates passed."/>
</target>

<target name="package" depends="verify">
    <!-- Create JAR or artifact -->
</target>

<target name="release" depends="package">
    <!-- Prepare release artifact -->
</target>
```

When running:

```bash
ant verify
```

Ant executes the dependencies of `verify`. If a check target fails, downstream dependent targets are not executed. Because `package` depends on `verify`, packaging cannot proceed after a mandatory quality gate fails.

Keep in mind that Ant processes targets according to the dependency graph. Independent targets may already have run before another target fails, depending on execution order and dependency relationships. Do not place release or upload actions in a target independent of the quality gate.

## 10. Distinguishing Warnings, Violations, and Execution Errors

A tool can return several kinds of outcomes:

| Outcome | Meaning | Recommended Behavior |
|---|---|---|
| Pass | Threshold met | Continue build |
| Warning | Issue to review, not yet blocking | Write report |
| Violation | Violates configured quality rule | Block if belonging to selected severity |
| Tool error | Tool could not complete check | Usually block build because quality is unverified |
| Configuration error | Invalid rule file or tool arguments | Block build and fix configuration |

Do not equate "zero violations" with "tool succeeded." If the tool could not find its configuration file or could not read source files, an empty report does not prove the code meets standards.

For tools that distinguish exit codes between violations and execution errors, preserve that distinction in reports so responders know how to fix it. For tools returning only a generic non-zero code, capture logs and preserve output reports if available.

If the project wants to allow warnings while blocking errors, configure severity levels directly in the analysis tool. If the tool supports count thresholds, use its native feature. When native support is absent, add a step converting structured reports into properties and `fail`; avoid parsing free-form logs.

## 11. Propagating Results Back to CI

CI typically runs Ant via a command such as:

```bash
ant -noinput clean verify
```

If the `verify` target completes, the Ant process returns a success exit code. If `fail`, Checkstyle, JaCoCo, JUnit, or a child tool fails the build, Ant exits with a non-zero code.

The pipeline must configure the build step to treat non-zero exit codes as failures. Example in a generic YAML pipeline:

```yaml
steps:
  - name: Verify
    run: ant -noinput clean verify
```

Exact syntax depends on the CI system, but the general rule is never to swallow or ignore Ant's exit code. If invoking Ant through a wrapper script, the script must propagate the exit code:

```bash
ant verify
status=$?
exit "$status"
```

If the script continues running other commands and returns the exit code of the last command, Ant's error can be masked. Save the exit code immediately after the Ant command and return it, or use shell-appropriate fail-fast settings.

Ant has a `-keep-going` option to continue independent targets after one target fails. Even then, the overall build result remains failed if any error occurred. This option is useful when collecting additional check results in the same run; do not use it to allow packaging or releasing to bypass mandatory gates.

## 12. Common Pitfalls When Setting Quality Gates

### Reports Contain Errors Yet the Build Passes

The tool may only write a report without returning a non-zero exit code. Enable fail-on-violation mode or parse structured results and use `fail` to block.

### Build Fails Without Producing a Report

The task may abort immediately upon detecting a violation before the formatter writes the file. Check task configuration, formatter ordering, and the report directory. If the tool supports a collect-first-then-fail mode, use it to retain full diagnostic details.

### Quality Gate Does Not Run in Release Targets

The release target might not depend on `verify`. Add the dependency relationship in the build file and verify both the default target and the exact commands CI invokes.

### Failure Property Always Exists

Standard Ant properties are immutable within a single run. If a property was set earlier, a later check result cannot overwrite it. Use dedicated property names, avoid setting default values for result properties, and avoid rerunning the same target within one project when independent outcomes are needed.

### Tool Fails to Run Yet Build Continues

If using `<exec failonerror="false">`, always inspect `resultproperty` afterward. Otherwise, launch failures or execution errors can go unnoticed.

### Coverage Threshold Has No Data

JaCoCo requires matching execution data and class files. Ensure tests run with the agent, data is written out, and report/check read the right file. Do not treat missing data as 0% coverage or arbitrarily passing; gate configuration should make this case explicit.

### Legacy Warnings Block Adopting New Gates

Use baselines or suppressions with documented reasons and owners. You can start by blocking severe errors or new violations, then raise requirements along a roadmap. Do not add global suppressions that nullify new rules.

## 13. Long-Term Operational Principles

- Place quality gates in the `verify` target and require packaging/release targets to depend on it.
- Choose clear quantitative thresholds and severities for each tool.
- Store reports in a stable directory such as `build/reports` so CI can collect artifacts.
- Distinguish violations from errors that prevent the tool from running.
- Use `failOnViolation`, native thresholds, `resultproperty`, `failureproperty`, or `errorproperty` when supported by tools; use `fail` to convert status into Ant build outcomes.
- Never ignore Ant's exit code in CI scripts.
- Test gates with both passing and failing cases to verify the pipeline returns the right status.
- When changing thresholds, document the reason and impact so the team understands why builds block.
- Keep logs and reports informative enough to fix errors without rerunning multiple times just to locate violations.

A quality gate is effective when thresholds are clearly defined, tools produce inspectable results, and Ant translates those results into build status. Using `verify` as a convergence point ensures all packaging and release flows pass through the same checks; `fail` together with task result properties propagates failures to the terminal and CI rather than leaving them buried in reports.
