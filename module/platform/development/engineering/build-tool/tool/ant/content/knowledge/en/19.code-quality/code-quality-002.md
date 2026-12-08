# Checking Code Conventions with Checkstyle

Checkstyle is a static analysis tool for Java source code that detects places that do not conform to the formatting conventions and quality rules agreed upon by the team. The tool reads source code, inspects its structure, and reports violations such as overly long lines, wildcard imports, missing curly braces, improper whitespace, or insufficient Javadoc.

In an Apache Ant project, Checkstyle can be integrated as a dedicated target. Developers can then run checks from the terminal, while CI can execute the exact same configuration before allowing a build or release. Rules are stored in configuration files and managed alongside source code, ensuring consistent results across machines.

Checkstyle focuses on coding conventions and certain source code analysis rules. It does not replace the compiler, unit tests, security checks, or design reviews. A program can compile successfully and still violate Checkstyle; conversely, source code with zero Checkstyle violations can still contain logic bugs.

## 1. What Does Checkstyle Check?

Checkstyle reads Java files and applies a set of check modules declared in the configuration. Each module is responsible for a rule or group of rules.

Commonly used rule groups:

| Group | Example | Purpose |
|---|---|---|
| Formatting | Indentation, LineLength, WhitespaceAround | Keep source code readable and consistent |
| Code structure | NeedBraces, AvoidNestedBlocks | Encourage clear code structure |
| Imports | AvoidStarImport, CustomImportOrder | Manage imports consistently |
| Naming | TypeName, MethodName, ConstantName | Standardize naming conventions |
| Javadoc | JavadocType, JavadocMethod | Standardize API documentation |
| Modifiers | ModifierOrder, RedundantModifier | Keep declarations clear |
| Size and complexity | MethodLength, CyclomaticComplexity | Detect overly complex methods or structures based on team thresholds |

Checkstyle has many more modules than the examples above. You should not enable all rules at once on a legacy codebase. Choose an appropriate set of rules, apply them consistently, and gradually tighten checks once the team resolves existing violations.

## 2. How Does Checkstyle Work with Ant?

Checkstyle is not a built-in task in Ant core. To invoke the Checkstyle task from a build file, you need to bring the Checkstyle library into Ant's environment and register the task with taskdef.

Basic flow:

~~~text
build.xml
   |
   +-- taskdef
   |     |
   |     +-- load Checkstyle Ant task from the Checkstyle library
   |
   +-- target checkstyle
         |
         +-- read config/checkstyle.xml
         |
         +-- select Java files via fileset
         |
         +-- run check modules
         |
         +-- write report
         |
         +-- decide whether build continues or fails
~~~

Three components must be distinguished:

- **Checkstyle tool JAR:** contains the tool and Ant task; must be loaded by Ant.
- **Configuration file:** defines which rules to apply.
- **Fileset:** specifies which source code files will be checked.

Declaring Checkstyle on Ant's classpath does not automatically add that library to the application's compile or runtime classpath. It is a build tool, not an application dependency.

## 3. Preparing Checkstyle for the Project

### 3.1. Choosing and Pinning a Version

Choose a Checkstyle version compatible with the JDK running Ant and the Java syntax used by the project. A Checkstyle version that is too old may fail to parse newer Java syntax; a newer version may require a newer JDK.

Do not download an arbitrary build or use dynamic names such as latest. Pin a specific version, store the artifact in a managed tool repository, and record its checksum according to the project's dependency policy.

Example structure:

~~~text
my-ant-project/
├── build.xml
├── config/
│   ├── checkstyle.xml
│   └── checkstyle-suppressions.xml
├── tools/
│   └── checkstyle/
│       └── checkstyle-<version>-all.jar
├── src/
│   ├── main/java/
│   └── test/java/
└── build/
    └── reports/
~~~

The name checkstyle-<version>-all.jar is illustrative. Replace <version> with the actual version chosen by the project. All-in-one artifacts typically bundle Checkstyle's required dependencies; if using a JAR without bundled dependencies, all required dependency libraries must be provided on the task's classpath.

### 3.2. Registering the Task with taskdef

Checkstyle provides the checkstyletask.properties resource for Ant to register the task. Example:

~~~xml
<property name="checkstyle.jar"
          location="${basedir}/tools/checkstyle/checkstyle-<version>-all.jar" />

<path id="checkstyle.tool.classpath">
    <pathelement location="${checkstyle.jar}" />
</path>

<taskdef resource="checkstyletask.properties"
         classpathref="checkstyle.tool.classpath" />
~~~

When the build file is loaded, Ant uses the above classpath to locate the resource and Checkstyle task implementation class. Targets can then invoke the checkstyle element.

If using a non-all artifact, add all required dependencies to the path. If taskdef reports that the resource or class cannot be found, verify the JAR name, version, classpath, and accompanying dependencies.

You can register the task using a specific class name if required by project configuration, but using the resource bundled with Checkstyle avoids manually mapping the task name to an implementation class.

## 4. Creating the checkstyle.xml Configuration File

### 4.1. Checker and TreeWalker Structure

A Checkstyle configuration usually has a root module named Checker. Check modules are placed directly under Checker or inside TreeWalker, depending on the rule type.

- Checker handles file-level or input-stream checks, such as line length and suppression filters.
- TreeWalker parses the Java syntax tree and runs modules that require AST structure, such as import, naming, or brace rules.

Basic configuration example:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">

    <module name="LineLength">
        <property name="fileExtensions" value="java" />
        <property name="max" value="120" />
    </module>

    <module name="TreeWalker">
        <module name="AvoidStarImport" />
        <module name="NeedBraces" />
        <module name="WhitespaceAround" />
    </module>

</module>
~~~

In this example:

- LineLength limits Java lines to 120 characters.
- AvoidStarImport requires importing individual classes instead of using wildcards.
- NeedBraces requires curly braces for control flow structures according to the module's rules.
- WhitespaceAround checks whitespace around supported operators and tokens.

This is a starter configuration, not a mandatory ruleset for every project. The team can adjust line limits, add naming/Javadoc checks, or remove rules that do not fit current conventions.

### 4.2. Placing Rules at the Correct Level

Not every module goes inside TreeWalker. For example, LineLength is a direct child module of Checker in the configuration above. Modules that need to analyze the Java syntax tree are placed inside TreeWalker.

If a module is placed at the wrong level, Checkstyle may report an invalid configuration or fail to initialize the module. When adding a rule, consult the module documentation to determine its parent module, required properties, default values, and supported versions.

### 4.3. Adjusting Module Properties

Many modules can be configured using property elements. For example, you can adjust the line length limit:

~~~xml
<module name="LineLength">
    <property name="fileExtensions" value="java" />
    <property name="max" value="100" />
</module>
~~~

Some modules support many different properties. Do not copy properties from one module to another without checking the documentation; property names and value types depend on each module.

## 5. Selecting Java Files with fileset

Ant uses fileset to define the set of files to check. Example checking only main source code:

~~~xml
<checkstyle config="${basedir}/config/checkstyle.xml">
    <fileset dir="${basedir}/src/main/java"
             includes="**/*.java" />
</checkstyle>
~~~

The **/*.java pattern selects Java files in the root directory and subdirectories. If the project has test source code, you can add a separate fileset:

~~~xml
<checkstyle config="${basedir}/config/checkstyle.xml">
    <fileset dir="${basedir}/src/main/java"
             includes="**/*.java" />
    <fileset dir="${basedir}/src/test/java"
             includes="**/*.java" />
</checkstyle>
~~~

You can exclude generated code or directories outside the team's conventions:

~~~xml
<fileset dir="${basedir}/src"
         includes="**/*.java"
         excludes="**/generated/**,**/vendor/**" />
~~~

Only exclude directories when there is a clear reason. If exclusions are too broad, important source code will go unchecked. Document the exclusion scope in the build file or project documentation.

If the project uses multiple source roots, add a corresponding fileset for each. Do not point fileset at the entire workspace or build directory, as it may accidentally scan generated code, compiled artifacts, or unpacked libraries.

## 6. Creating a Checkstyle Target in build.xml

### 6.1. Check and Report Saving Target

Basic target example:

~~~xml
<property name="checkstyle.config"
          location="${basedir}/config/checkstyle.xml" />
<property name="checkstyle.report.dir"
          location="${basedir}/build/reports" />
<property name="checkstyle.report"
          location="${checkstyle.report.dir}/checkstyle.xml" />

<target name="prepare-checkstyle-report">
    <mkdir dir="${checkstyle.report.dir}" />
</target>

<target name="checkstyle" depends="prepare-checkstyle-report">
    <checkstyle config="${checkstyle.config}"
                failOnViolation="true">
        <fileset dir="${basedir}/src/main/java"
                 includes="**/*.java" />
        <formatter type="xml"
                   toFile="${checkstyle.report}" />
    </checkstyle>
</target>
~~~

This target performs the following steps:

1. Creates the report directory.
2. Reads the Checkstyle configuration file.
3. Selects Java source files in src/main/java.
4. Runs the check modules.
5. Writes results in XML format.
6. Fails the build if violations occur according to the failOnViolation policy.

The failOnViolation attribute controls whether the task fails the build when violations are detected. For CI, enable it so quality rules become a pipeline condition. If set to false, the task can generate reports while the build continues; in that case, another step is needed to read the results and determine status.

### 6.2. Saving Human-Readable Reports

You can generate a plain text report alongside XML:

~~~xml
<checkstyle config="${checkstyle.config}"
            failOnViolation="true">
    <fileset dir="${basedir}/src/main/java"
             includes="**/*.java" />
    <formatter type="plain"
               toFile="${checkstyle.report.dir}/checkstyle.txt" />
    <formatter type="xml"
               toFile="${checkstyle.report}" />
</checkstyle>
~~~

Plain text reports are convenient for reading in a terminal or downloading. XML is suitable for CI systems, dashboards, or result aggregation tools.

If the build fails due to violations, keep the report as a job artifact so developers know the file, line, and module causing the error. Pipeline configuration should preserve reports even when the Checkstyle step returns a failed status.

## 7. Controlling Strictness

### 7.1. failOnViolation

When failOnViolation="true", violations detected by Checkstyle cause the task to report an error as configured. This is the right choice when the team wants all new changes to comply with conventions.

When failOnViolation="false", the task can complete and produce a report without failing the build solely due to violations. This is useful during initial adoption on a legacy codebase, but warning-only status should not persist indefinitely without a remediation plan.

You can separate two targets:

~~~xml
<target name="checkstyle-report">
    <checkstyle config="${checkstyle.config}"
                failOnViolation="false">
        <fileset dir="${basedir}/src/main/java"
                 includes="**/*.java" />
        <formatter type="xml"
                   toFile="${checkstyle.report}" />
    </checkstyle>
</target>

<target name="checkstyle-strict">
    <checkstyle config="${checkstyle.config}"
                failOnViolation="true">
        <fileset dir="${basedir}/src/main/java"
                 includes="**/*.java" />
        <formatter type="plain" />
    </checkstyle>
</target>
~~~

The report target is for collecting and viewing results; the strict target is for the pipeline or mandatory verification step. Both should use the same config so you do not end up with two different rulesets.

### 7.2. Per-Module Severity

Checkstyle modules can configure a severity level, typically error, warning, info, or ignore. Severity levels help classify the importance of violations in reports.

Example:

~~~xml
<module name="TreeWalker">
    <module name="AvoidStarImport">
        <property name="severity" value="error" />
    </module>
    <module name="NeedBraces">
        <property name="severity" value="warning" />
    </module>
</module>
~~~

Severity classifies messages. How the Ant task decides to fail also depends on the failOnViolation configuration and the behavior of the Checkstyle/task version in use. Check the documentation for your project's version and verify with an intentional violation before relying on severity for CI branching.

Do not treat all warnings as harmless. The team should agree on which rules are mandatory and which are merely advisory.

## 8. Using Controlled Suppressions

In an existing codebase, some files may not immediately comply with new rules. Checkstyle supports suppressions to ignore specific violations within a defined scope.

You can declare SuppressionFilter in the configuration:

~~~xml
<module name="Checker">
    <module name="SuppressionFilter">
        <property name="file"
                  value="${config_loc}/checkstyle-suppressions.xml" />
    </module>

    <module name="TreeWalker">
        <module name="AvoidStarImport" />
        <module name="NeedBraces" />
    </module>
</module>
~~~

The path config_loc is a configuration variable often passed to Checkstyle to point to the directory containing the config. If using this variable, make sure the Ant task provides the corresponding property or replace it with an explicit path suited to your project structure.

A suppression file can look like this:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE suppressions PUBLIC
    "-//Checkstyle//DTD SuppressionFilter Configuration 1.2//EN"
    "https://checkstyle.org/dtds/suppressions_1_2.dtd">

<suppressions>
    <suppress checks="LineLength"
              files="LegacyAdapter\.java"
              lines="40-45"
              message=".*" />
</suppressions>
~~~

This example illustrates restricting suppression by file name, lines, and check type. Adjust regular expressions to match the actual paths and messages in reports.

Suppressions should be narrow and justified:

- Only exclude files or lines that genuinely need it.
- Document the reason and resolution deadline if it is a temporary exception.
- Do not exclude entire modules or entire directories just to get a green build.
- Review suppressions when the source code is edited or rules are updated.

If a rule does not fit the project, decide explicitly whether to change the shared configuration. Do not use suppressions to mask configuration design flaws.

## 9. Integrating Checkstyle into the Build Flow

### 9.1. Standalone Execution

Developers can run:

~~~text
ant checkstyle
~~~

This command runs only the Checkstyle target and its dependencies. It is a fast way to check source code before committing.

You can run the strict target:

~~~text
ant checkstyle-strict
~~~

Target names depend on the project build file. Keep names consistent between documentation and CI configuration.

### 9.2. Attaching to verify or ci Targets

You can create aggregate targets:

~~~xml
<target name="verify"
        depends="compile,checkstyle,test" />

<target name="ci"
        depends="clean,verify,package" />
~~~

When invoking ant ci, Ant executes dependent targets according to the dependency graph. If Checkstyle or tests fail the build, the aggregate target cannot complete successfully.

Do not let package or deploy targets bypass Checkstyle if the release process requires this check. Clearly define which target is the main CI flow and ensure release jobs invoke that target.

### 9.3. Checking New Code vs. the Entire Codebase

Some teams only want to check changed code in pull requests while running full Checkstyle periodically. The Checkstyle Ant task accepts a fileset; you can supply a list of changed files via a list-generation step or an appropriate dynamic fileset.

However, do not let local and CI targets use different rulesets without good reason. If CI only checks changed code, you should still run a periodic job across the entire codebase to catch existing violations or config drift.

## 10. Organizing Configuration by Project

### 10.1. Keeping Configuration in the Repository

Store the following files alongside source code:

~~~text
config/
├── checkstyle.xml
└── checkstyle-suppressions.xml

tools/
└── checkstyle/
    └── checkstyle-<version>-all.jar

build/
└── reports/
    ├── checkstyle.xml
    └── checkstyle.txt
~~~

This ensures all developers and CI runners use the same tool version and the same rules. When the team changes conventions, config changes are reviewed as part of the codebase.

The build/reports directory is generated output, typically ignored in Git and saved as a CI artifact. The Checkstyle tool and config are build inputs and must be version-managed according to project policy.

### 10.2. Passing Properties to the Configuration

If the config needs relative paths, you can pass a properties file to the Checkstyle task:

~~~xml
<checkstyle config="${checkstyle.config}"
            properties="${basedir}/config/checkstyle.properties"
            failOnViolation="true">
    <fileset dir="${basedir}/src/main/java"
             includes="**/*.java" />
</checkstyle>
~~~

The properties file can contain values referenced from the Checkstyle configuration, depending on the task version's property expansion mechanism. Confirm property names and loading order in the corresponding Checkstyle documentation. Do not confuse Ant project properties with the properties file Checkstyle uses to expand values inside its config.

## 11. Checkstyle and Other Quality Tools

Checkstyle is only one part of a code quality workflow. Other tools serve different purposes:

| Tool or Step | Primary Goal |
|---|---|
| Checkstyle | Code conventions, formatting, structure, and certain static rules |
| javac | Verify whether source code compiles |
| Unit tests | Verify component behavior against test cases |
| Integration tests | Verify coordination across multiple components |
| Deep static analysis | Detect certain logic errors, bug patterns, or security issues |
| Code review | Evaluate design, maintainability, business requirements, and risks |

Do not use Checkstyle as sole proof that code is bug-free. A class can completely obey formatting rules while still computing wrong results or mishandling exceptions.

A typical pipeline runs in this order:

~~~text
checkout source
      |
      v
prepare tools/dependencies
      |
      v
Checkstyle
      |
      v
compile
      |
      v
unit tests
      |
      v
package
      |
      v
publish artifact
~~~

Running Checkstyle early catches convention errors before spending time on heavier build steps. The exact order may vary depending on project dependencies, but mandatory checks must be wired into the CI target.

## 12. Handling Legacy Codebases During Initial Adoption

If a project has years of source code, enabling dozens of rules with failOnViolation="true" can fail the entire build immediately. You can roll it out in phases:

1. Pick a small, clear, high-value group of rules.
2. Run Checkstyle across the entire codebase to establish a status report.
3. Fix common or high-impact violations.
4. Use narrow suppressions for legacy code that cannot be fixed yet.
5. Enable failOnViolation in CI for the agreed-upon rules.
6. Add new rules in batches and review their impact.
7. Remove suppressions once the affected code has been fixed.

To prevent introducing new violations while the full codebase is still being cleaned up, teams can compare reports against a baseline or check only changed files. Baseline mechanisms must be carefully managed so they do not turn into a permanent ignore list.

Do not automatically delete or rewrite the entire codebase just to silence Checkstyle. Broad formatting changes can distort diffs, cause merge conflicts, or hinder code reviews. Use formatters and apply changes in controllable scopes.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Ant reports checkstyle task unrecognized | taskdef not registered or Checkstyle JAR missing | Check taskdef resource, classpath, and dependencies |
| checkstyletask.properties not found | Artifact lacks the resource or classpath points elsewhere | Use the proper distribution and inspect JAR contents |
| Checkstyle cannot parse newer Java syntax | Checkstyle version is too old for the source language | Upgrade to a project-approved tool version |
| Config reports invalid module | Module placed at wrong level or wrong name/property | Check module documentation and placement under Checker/TreeWalker |
| Configuration file not found | Relative config path resolved from an unexpected working directory | Use basedir and location to build explicit paths |
| No files checked | Fileset has wrong root directory or mismatched include/exclude | Check source root and **/*.java pattern |
| Report not generated | Destination directory does not exist or insufficient write permissions | Create directory beforehand and check permissions |
| Build succeeds despite violations | failOnViolation=false or target not wired into CI flow | Enable failOnViolation and attach target to verify/ci |
| Too many violations in legacy codebase | Rules enabled too broadly at once | Roll out in phases and use controlled suppressions |
| CI and local produce different results | Different Checkstyle versions or configs | Pin artifact/config and print tool version in logs |
| Generated files trigger errors | Fileset includes generated or build directories | Exclude directories outside check scope properly |

When investigating, determine whether the failure occurs during task loading, config reading, file selection, module execution, or report writing. Each category has different root causes; editing rule configs will not fix classpath or file permission errors.

## 14. Checklist for Integrating Checkstyle with Ant

- [ ] Selected a Checkstyle version compatible with the project's JDK and Java syntax.
- [ ] Stored the Checkstyle artifact in a managed location and pinned its version.
- [ ] Registered the task via taskdef with a complete classpath.
- [ ] Created config/checkstyle.xml with modules placed at the proper levels.
- [ ] Defined source roots to check using fileset.
- [ ] Intentionally excluded generated or out-of-scope source code.
- [ ] Created the report directory before running the task.
- [ ] Configured appropriate formatters to save reports.
- [ ] Decided failOnViolation according to project policy.
- [ ] Attached the Checkstyle target to verify or CI if it is a mandatory step.
- [ ] Managed suppressions narrowly, with justification and reviewability.
- [ ] Ensured local and CI environments use the same tool and configuration.

## 15. Maintenance Principles

- Treat Checkstyle as an independent source check step in the Ant build.
- Pin the Checkstyle version and manage the JAR alongside build tools.
- Keep config in the repository so the team and CI use the same rules.
- Choose rules that match project conventions rather than enabling every rule mechanically.
- Use fileset to scope to the exact source roots.
- Generate XML or plain text reports to assist with fixing violations.
- Enable failOnViolation for rules that have become mandatory conditions.
- Use suppressions with narrow scope and documented justification.
- Do not confuse Checkstyle with the compiler, tests, or security analysis tools.
- Verify tool versions, configs, and CI targets to prevent environment drift.

When Checkstyle is integrated as an explicit Ant target, coding conventions become an executable and repeatable part of the build process. The team can standardize Java style, catch violations early, and keep check results consistent across developer machines and CI.
