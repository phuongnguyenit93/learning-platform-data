# Validating Input Parameters Before Delete, Write, and Publish Operations in Apache Ant

Apache Ant automates compiling, copying, deleting files, packaging, and publishing. These steps often accept configuration via properties, command-line arguments, or environment variables. If an incorrect parameter passes straight into a data-modifying operation, the consequences can go beyond a single failed build: accidentally deleting a directory, overwriting outputs, pushing the wrong artifact to a release target, or publishing an untested version.

Under **build security**, input parameter validation is about turning assumptions into explicit conditions **before** running dangerous targets. A good buildfile should specify: which parameters are required, which values are allowed, which paths may be written/deleted, which artifact is to be published, and where the build must stop when conditions are not met.

This lesson uses built-in Apache Ant tasks such as `<property>`, `<condition>`, `<fail>`, `<available>`, and `<echo>` to build practical checks. The examples favor allowlist-based configuration and fixed destination paths, because that restricts errors more simply than accepting arbitrary free-form paths.

## 1. Error-Prone Inputs

A target can receive parameters from multiple sources:

| Input Source | Example | Risk If Used Immediately |
| --- | --- | --- |
| Command-line `-D` option | `-Doutput.dir=...` | Writing to or deleting an unintended directory |
| Property in `build.xml` | `<property name="release.channel" value="prod"/>` | Default value accidentally used for a critical environment |
| External property file | `<property file="local.properties"/>` | Stale values or values from another machine |
| Environment variable | `env.DEPLOY_HOST`, `env.PUBLISH_DIR` | Wrong server, path, or account |
| Output from a previous task | Artifact name, version, staging directory | Propagating unverified data |
| Command or script file | `<exec>` receiving executable and arguments | Running the wrong tool or passing dangerous arguments |

In particular, tasks such as `<delete>`, `<copy>`, `<move>`, `<replace>`, `<echo file="...">`, `<zip>`, `<jar>`, and external release tools can modify data. How checks are written should depend on the **impact of the operation**, not merely on whether a property is declared.

Error-prone example:

```xml
<project name="unsafe" default="clean">
    <property name="cleanup.dir" value="build"/>
    <target name="clean">
        <delete dir="${cleanup.dir}"/>
    </target>
</project>
```

A user can pass `-Dcleanup.dir=...` at invocation. In Ant, properties are generally not overwritten once set, and user properties from `-D` take high precedence; thus the supplied value can dictate which directory is deleted. An unvalidated parameter directly affects `<delete>`.

Instead of letting the caller specify an arbitrary deletion path, explicitly define **supported cleanup scopes**, then map that choice to a fixed directory inside the project.

## 2. Understanding Property Mechanics Before Writing Conditions

In Ant, properties are generally **set-once**: once a property has a value, subsequent property assignments usually cannot overwrite the existing value. A `-Dname=value` argument on the command line creates a high-precedence user property.

Example:

```xml
<project name="property-demo" default="show">
    <property name="build.mode" value="development"/>

    <target name="show">
        <echo message="Mode: ${build.mode}"/>
    </target>
</project>
```

Normal run:

```bash
ant -f build.xml show
```

The value is `development`. Yet when called as:

```bash
ant -f build.xml -Dbuild.mode=production show
```

The value `production` is used instead of the default in the file. Therefore, **never treat `<property name="..." value="..."/>` as a barrier preventing the caller from supplying another value**.

Another point: if `${some.name}` is referenced while the property is undefined, Ant generally leaves the unexpanded reference string intact. That is not equivalent to a safely checked empty value. Do not rely on unresolved paths always failing at the right moment.

For required parameters, you should:

1. Not supply defaults for inputs that operators are expected to pass intentionally.
2. Check presence with `<fail unless="...">`.
3. Check the value domain with `<condition>` or a condition nested inside `<fail>`.
4. Execute data-modifying tasks only after all checks pass.

Example:

```xml
<target name="validate-mode">
    <fail unless="build.mode"
          message="Required: -Dbuild.mode=dev or -Dbuild.mode=ci"/>

    <condition property="build.mode.valid">
        <or>
            <equals arg1="${build.mode}" arg2="dev"/>
            <equals arg1="${build.mode}" arg2="ci"/>
        </or>
    </condition>

    <fail unless="build.mode.valid"
          message="Invalid build.mode: expected dev or ci"/>
</target>
```

The `<equals>` condition intentionally permits only the two allowed values. A property merely being present does not make it valid: `-Dbuild.mode=unexpected` must stop the build.

## 3. Checking Presence, Empty Values, and Allowed Values

There are three distinct questions:

- **Is the parameter present?** Use `<fail unless="param">` or `<isset property="param"/>`.
- **Is the parameter in the right value domain?** Use `<equals>`, `<matches>`, and combinations of `<and>`/`<or>`/`<not>`.
- **Does the parameter fit the upcoming operation?** Use specific rules for delete, write, or publish.

Example accepting a release channel allowing only `staging` and `production`:

```xml
<target name="validate-channel">
    <fail unless="release.channel"
          message="Missing -Drelease.channel=staging|production"/>

    <condition property="release.channel.allowed">
        <or>
            <equals arg1="${release.channel}"
                    arg2="staging"
                    casesensitive="true"
                    trim="false"/>
            <equals arg1="${release.channel}"
                    arg2="production"
                    casesensitive="true"
                    trim="false"/>
        </or>
    </condition>

    <fail unless="release.channel.allowed"
          message="release.channel must be staging or production"/>
</target>
```

`-Drelease.channel=` creates a property that is defined yet holds an empty value. A plain `unless` check only tests whether the property is set; the `equals` condition rejects empty values and every other choice.

In validation targets, each result property such as `release.channel.allowed` should have a dedicated purpose-specific name. Do not reuse one generic condition property across multiple distinct checks, because a property once set will not automatically turn false when a subsequent condition is not met.

### Pattern-Based Version Validation

If release standards require a version formatted as `MAJOR.MINOR.PATCH`, validate with a `matches` condition:

```xml
<target name="validate-version">
    <fail unless="release.version"
          message="Missing -Drelease.version=MAJOR.MINOR.PATCH"/>

    <condition property="release.version.valid">
        <matches string="${release.version}"
                 pattern="^[0-9]+\.[0-9]+\.[0-9]+$"/>
    </condition>

    <fail unless="release.version.valid"
          message="release.version must look like 1.2.3"/>
</target>
```

This pattern accepts `1.2.3` and rejects `latest`, `1.2`, and strings with extra characters. This is a **syntactic check**; it does not verify that the version is actually higher than the previous one, does not yet exist in the release repository, or follows full Semantic Versioning rules. Such business rules require separate checks.

Do not interpolate an unvalidated version string into filenames or release tool arguments. For example, a version containing path separators could send the target file somewhere far from intended if configuration allows it.

## 4. Placing Validation Steps as Dependencies of Side-Effecting Targets

Good validation depends heavily on **execution order**. In Ant, `depends` determines which targets must finish before the current target.

```xml
<project name="guard-demo" default="help">
    <target name="help">
        <echo message="Use -Dclean.scope=generated clean-generated"/>
    </target>

    <target name="validate-clean">
        <fail unless="clean.scope"
              message="Specify -Dclean.scope=generated"/>

        <fail message="Only clean.scope=generated is allowed">
            <condition>
                <not>
                    <equals arg1="${clean.scope}"
                            arg2="generated"/>
                </not>
            </condition>
        </fail>
    </target>

    <target name="clean-generated" depends="validate-clean">
        <delete dir="build/generated"/>
    </target>
</project>
```

In this example:

- Running `ant -f build.xml` displays only the usage message because the default target is `help`.
- Running `ant -f build.xml clean-generated` stops when `clean.scope` is missing.
- Running `ant -f build.xml -Dclean.scope=all clean-generated` also stops.
- Only when calling `ant -f build.xml -Dclean.scope=generated clean-generated` can Ant execute `<delete>` on the **fixed** directory `build/generated`.

This is intentional design: the operator confirms a **predefined scope**, rather than typing an arbitrary path.

### Why Is Using Only a Target's `if` Attribute Insufficient?

Suppose:

```xml
<target name="release" depends="package"
        if="release.confirmed">
    <!-- publish -->
</target>
```

In Ant, `if`/`unless` on a target decides whether to run that target's **body**; its dependency targets are still resolved according to `depends`. If `package` already deleted or rewrote files, those operations can occur before `release`'s condition is evaluated.

Furthermore, `if="release.confirmed"` checks only whether the property **is set**, not whether `release.confirmed=true`. A value of `false` can still cause the target to be considered satisfied because the property exists.

For critical steps, create an explicit `validate-release` target and place it ahead of every data-modifying target in the dependency chain:

```xml
<target name="release" depends="validate-release,package">
    <!-- publish after validate-release and package succeed -->
</target>
```

Steps inside `package` must also have their own guards if they can be invoked directly and perform dangerous operations themselves.

## 5. Delete Operations: Limit Scope Instead of Accepting Free-Form Paths

`<delete>` is a task requiring careful control because deleting a directory tree can destroy real data. Wiring it directly to a free-form input parameter is a warning sign:

```xml
<!-- Should not be used for operator-invoked cleanup commands -->
<target name="clean-anything">
    <delete dir="${delete.path}"/>
</target>
```

If the caller mistakenly sets `delete.path` to a parent directory or an unauthorized location, the task can delete data outside the intended scope. Checking only that the property exists does not solve the risk.

A safer approach is creating targets with fixed destination paths or an **allowlist of choices**:

```xml
<project name="safe-clean" default="help" basedir=".">
    <target name="help">
        <echo message="Available cleanup: generated, test-results"/>
    </target>

    <target name="validate-clean">
        <fail unless="clean.scope"
              message="Required: -Dclean.scope=generated|test-results"/>

        <condition property="clean.generated.allowed">
            <equals arg1="${clean.scope}" arg2="generated"/>
        </condition>
        <condition property="clean.tests.allowed">
            <equals arg1="${clean.scope}" arg2="test-results"/>
        </condition>
        <condition property="clean.scope.valid">
            <or>
                <isset property="clean.generated.allowed"/>
                <isset property="clean.tests.allowed"/>
            </or>
        </condition>

        <fail unless="clean.scope.valid"
              message="Unknown clean.scope"/>
    </target>

    <target name="clean-generated" depends="validate-clean"
            if="clean.generated.allowed">
        <delete dir="build/generated"/>
    </target>

    <target name="clean-test-results" depends="validate-clean"
            if="clean.tests.allowed">
        <delete dir="build/test-results"/>
    </target>

    <target name="clean"
            depends="clean-generated,clean-test-results"/>
</project>
```

This example uses fixed deletion targets and prior validation. However, to reduce confusion if someone invokes `clean-generated` or `clean-test-results` directly with a different scope, design the build API more cleanly: expose only a single `clean` target, follow a naming convention for internal helper targets, and document calling only through `clean`. If sub-targets themselves must be protected when called directly, add scope checks directly inside each target before `<delete>` instead of relying only on `if`, which could skip the work.

### String Checks Alone Cannot Guarantee an Arbitrary Path Is Safe

Paths with `../`, `/` and `\` separators, drive letters, UNC paths, absolute paths, case differences, and symlinks can make different strings point to the same real location. A check like “string starts with `build/`” does not guarantee the path remains inside `build` after normalization.

If business requirements **mandate** allowing arbitrary paths, validation must handle absolute paths, normalization/canonical paths, allowed roots, and the possibility of symlinks leading outside scope; it must also consider filesystem changes between check time and operation time. Such checks typically require custom tasks or tightly controlled programs rather than a simple `<equals>` in XML.

For standard project cleanup targets, a fixed directory such as `build/classes` or `build/generated` is usually a clearer and lower-risk choice.

## 6. Write Operations: Define Outputs Clearly and Avoid Unintended Overwrites

Not only `<delete>`, file-writing tasks also need preflight checks. Example:

```xml
<copy file="config/app.properties"
      tofile="${output.path}"/>
```

If `output.path` is unvalidated, the task might write into the source directory, an active configuration, or an unexpected location. Likewise, `<echo file="...">`, `<move>`, and `<zip destfile="...">` should also have pre-designed destinations.

### Prefer Destination Paths Derived from a Build-Managed Root

```xml
<project name="safe-write" default="stage" basedir=".">
    <property name="stage.dir" location="build/staging"/>

    <target name="validate-input">
        <available file="src/main/resources/config/app.properties"
                   type="file"
                   property="config.source.exists"/>
        <fail unless="config.source.exists"
              message="Missing config/app.properties"/>
    </target>

    <target name="stage" depends="validate-input">
        <mkdir dir="${stage.dir}"/>
        <copy file="src/main/resources/config/app.properties"
              tofile="${stage.dir}/app.properties"
              overwrite="false"/>
    </target>
</project>
```

The staging directory sits under `build` and does not accept arbitrary CLI paths. `<available>` checks that the source file exists before creating directories and writing. `overwrite="false"` is not a mechanism preventing every overwrite case: `copy` uses timestamp and file-state update logic and can still write when warranted. If the true requirement is **never overwriting an existing artifact**, check destination existence and fail explicitly.

### Blocking Already-Existing Artifact Names

```xml
<target name="validate-new-output">
    <available file="dist/app.jar"
               type="file"
               property="dist.app.exists"/>
    <fail if="dist.app.exists"
          message="dist/app.jar already exists; use a new version"/>
</target>

<target name="write-new-output" depends="validate-new-output">
    <mkdir dir="dist"/>
    <jar destfile="dist/app.jar" basedir="build/classes"/>
</target>
```

This check is meaningful for a single Ant run in a controlled environment. It is not an exclusive lock across multiple processes: if two builds check the same non-existent file and then both write, a race condition can still happen. For shared release artifact repositories, add locking, immutable versions, or checked publish operations on the storage side.

## 7. Publishing: Confirm Intent, Channel, and Version

Publishing usually has greater impact than internal builds: artifacts go to shared repositories, deployment systems, or end users. At minimum, conditions like the following are needed:

- Explicit confirmation, for example `-Drelease.confirm=RELEASE`.
- Release channel/destination belonging to an allowed list.
- Well-formed version not yet used according to the release system's rules.
- Artifact present and produced from an appropriate build/test run.
- Credentials and write permissions supplied for the right environment; do not hardcode tokens directly in the buildfile.

**Do not use property existence as confirmation.** Example:

```xml
<target name="publish" if="release.confirm">
    <!-- publishing action -->
</target>
```

Running `-Drelease.confirm=false` still defines the property, failing the intent of “publish only when true”. Use exact value matching:

```xml
<target name="validate-release">
    <fail unless="release.confirm"
          message="Missing -Drelease.confirm=RELEASE"/>
    <fail unless="release.channel"
          message="Missing -Drelease.channel=staging|production"/>
    <fail unless="release.version"
          message="Missing -Drelease.version=MAJOR.MINOR.PATCH"/>

    <condition property="release.confirm.valid">
        <equals arg1="${release.confirm}"
                arg2="RELEASE"
                casesensitive="true"/>
    </condition>
    <fail unless="release.confirm.valid"
          message="Pass -Drelease.confirm=RELEASE to publish"/>

    <condition property="release.channel.valid">
        <or>
            <equals arg1="${release.channel}" arg2="staging"/>
            <equals arg1="${release.channel}" arg2="production"/>
        </or>
    </condition>
    <fail unless="release.channel.valid"
          message="Invalid release.channel"/>

    <condition property="release.version.valid">
        <matches string="${release.version}"
                 pattern="^[0-9]+\.[0-9]+\.[0-9]+$"/>
    </condition>
    <fail unless="release.version.valid"
          message="Invalid release.version"/>
</target>
```

Example command:

```bash
ant -f build.xml -Drelease.confirm=RELEASE -Drelease.channel=staging -Drelease.version=1.2.3 publish
```

Across different shells, quoting for values with spaces can vary; all values in the example have no spaces.

**Note on channel checks:** validating that `production` is an allowed value does not verify that the caller is authorized to release to production. Account permissions, approvals, and repository policies must still be enforced externally/at the receiving system.

### Routing to Fixed Destinations by Channel

If local builds must distinguish staging and production directories, you can declare a conditional target after validation:

```xml
<target name="validate-release">
    <!-- Required checks from the example above -->
</target>

<target name="select-channel" depends="validate-release">
    <condition property="release.out.dir"
               value="dist/staging"
               else="dist/production">
        <equals arg1="${release.channel}" arg2="staging"/>
    </condition>
</target>

<target name="publish" depends="select-channel">
    <mkdir dir="${release.out.dir}"/>
    <copy file="dist/app.jar"
          tofile="${release.out.dir}/app-${release.version}.jar"/>
</target>
```

This snippet illustrates selecting a path based on an **already-validated** channel. Do not use this snippet standalone without full validation and artifact checks; otherwise, `else="dist/production"` could route invalid values to production. Real workflows typically publish through a managed API/repository rather than just copying files into a directory.

## 8. Sample Buildfile: Guarding Delete, Write, and Publish Together

The following self-contained example uses Java sources in `src/main/java`, compiles into `build/classes`, and packages `dist/app.jar`. Target `clean-generated` deletes only a fixed build directory when the scope is valid. Target `publish-local` illustrates **creating a versioned copy in a local release directory**, without uploading to an external system yet.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="safe-ant-build" default="help" basedir=".">
    <property name="classes.dir" location="build/classes"/>
    <property name="jar.file" location="dist/app.jar"/>
    <property name="published.dir" location="dist/published"/>

    <target name="help">
        <echo message="Build: ant -f build.xml package"/>
        <echo message="Clean: ant -f build.xml -Dclean.scope=classes clean-generated"/>
        <echo message="Publish local: ant -f build.xml -Drelease.confirm=RELEASE -Drelease.version=1.2.3 publish-local"/>
    </target>

    <target name="validate-clean">
        <fail unless="clean.scope"
              message="Missing -Dclean.scope=classes"/>
        <condition property="clean.scope.valid">
            <equals arg1="${clean.scope}" arg2="classes"/>
        </condition>
        <fail unless="clean.scope.valid"
              message="Only clean.scope=classes is supported"/>
    </target>

    <target name="clean-generated" depends="validate-clean">
        <delete dir="${classes.dir}"/>
    </target>

    <target name="validate-build-input">
        <available file="src/main/java"
                   type="dir"
                   property="java.source.exists"/>
        <fail unless="java.source.exists"
              message="Missing src/main/java"/>
    </target>

    <target name="compile" depends="validate-build-input">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="dist"/>
        <jar destfile="${jar.file}"
             basedir="${classes.dir}"/>
    </target>

    <target name="validate-release">
        <fail unless="release.confirm"
              message="Missing -Drelease.confirm=RELEASE"/>
        <fail unless="release.version"
              message="Missing -Drelease.version=MAJOR.MINOR.PATCH"/>

        <condition property="release.confirm.valid">
            <equals arg1="${release.confirm}"
                    arg2="RELEASE"/>
        </condition>
        <fail unless="release.confirm.valid"
              message="Explicit confirmation required"/>

        <condition property="release.version.valid">
            <matches string="${release.version}"
                     pattern="^[0-9]+\.[0-9]+\.[0-9]+$"/>
        </condition>
        <fail unless="release.version.valid"
              message="Version must match MAJOR.MINOR.PATCH"/>
    </target>

    <target name="publish-local"
            depends="validate-release,package">
        <available file="${published.dir}/app-${release.version}.jar"
                   type="file"
                   property="release.destination.exists"/>
        <fail if="release.destination.exists"
              message="Version already exists in local published directory"/>
        <mkdir dir="${published.dir}"/>
        <copy file="${jar.file}"
              tofile="${published.dir}/app-${release.version}.jar"
              overwrite="false"/>
        <echo message="Published locally: version ${release.version}"/>
    </target>
</project>
```

Normal build invocation:

```bash
ant -f build.xml package
```

Request deleting the classes directory with scope confirmation:

```bash
ant -f build.xml -Dclean.scope=classes clean-generated
```

Request creating a local release:

```bash
ant -f build.xml -Drelease.confirm=RELEASE -Drelease.version=1.2.3 publish-local
```

In this example, the default target `help` touches no data. The cleanup target uses a fixed path `build/classes`; `publish-local` checks confirmation and version **before** running `package`, then rejects an already-existing destination filename. Copying to `dist/published` only illustrates write protection; real release workflows need tests, artifact checks, authentication, and destination repository authorization.

One caveat: `classes.dir`, `jar.file`, and `published.dir` in the example are declared with properties and can ordinarily be overridden via `-D` by the caller. In strict builds, if destination paths must remain fixed, avoid making them externally overridable parameters, or add a validation step checking exact equality against allowed paths prior to the operation. A default property **does not create a security boundary**.

## 9. Locking Output Paths When Customization Is Required

Sometimes CI must pass a dedicated working directory, such as a build running in a temporary workspace. In that case, restrict choices to a **predefined set of names/targets**, or use a property derived from a runner-managed workspace rather than accepting an arbitrary directory.

Example logic selecting a directory from a valid profile:

```xml
<target name="validate-profile">
    <fail unless="build.profile"
          message="Pass -Dbuild.profile=dev|ci"/>
    <condition property="profile.valid">
        <or>
            <equals arg1="${build.profile}" arg2="dev"/>
            <equals arg1="${build.profile}" arg2="ci"/>
        </or>
    </condition>
    <fail unless="profile.valid"
          message="build.profile must be dev or ci"/>
</target>

<target name="select-output" depends="validate-profile">
    <condition property="selected.output"
               value="build/ci-output"
               else="build/dev-output">
        <equals arg1="${build.profile}" arg2="ci"/>
    </condition>
</target>

<target name="prepare-output" depends="select-output">
    <mkdir dir="${selected.output}"/>
</target>
```

In Ant, properties can be set externally before the buildfile sets values, so for parameters affecting real deletions/writes, **validate the final value actually used**. If an internal path must not be changeable by callers, enforce it with runner rules and permissions, or use a dedicated task with an allowlist instead of relying on `<property>` order.

Do not allow values like `.`, `..`, `/`, drive letters, or network paths to enter `<delete>`/`<copy>` merely because they pass through an Ant property. Blocking simple substrings can help, but restricting paths with a **known list of valid destinations** is easier to verify than trying to anticipate every dangerous path representation.

## 10. Separating Validation from Execution and Avoiding Early Side Effects

Some buildfiles perform file writes at project level or inside dependency targets before reaching the confirmation step. Once those operations have already run, late validation is no longer helpful.

Inappropriate ordering example:

```xml
<target name="publish" depends="package,validate-release">
    <!-- upload -->
</target>
```

`package` runs before `validate-release` per the dependency list on a single invocation. If `package` overwrites or deletes files, the caller may already have caused changes before the release is rejected.

Place the validation step first:

```xml
<target name="publish" depends="validate-release,package">
    <!-- upload only after required steps succeed -->
</target>
```

Since `package` may also be invoked standalone, design appropriate checks for that target itself. Conditions can differ: developers may build anytime, whereas publishing requires confirmation and credentials; deleting released artifacts must face stricter policy than deleting compiled classes.

Validation targets should be written purely to verify state without causing side effects: use `fail`, `condition`, `available`, and controlled `echo`. Tool installation, directory creation, or dependency downloads should be clearly separated from these input checks.

## 11. Parameters Passed to `exec` and External Release Tools

When an external release CLI is needed instead of Ant tasks, avoid interpolating user strings into manually assembled shell commands.

Error-prone example:

```xml
<exec executable="sh" failonerror="true">
    <arg value="-c"/>
    <arg value="publish --version ${release.version}"/>
</exec>
```

The string passed to `sh -c` is parsed by the shell, so special characters in `release.version` can alter command meaning. That is why inputs must be validated and running through a shell avoided when unnecessary.

Prefer a fixed executable with separate arguments:

```xml
<exec executable="publish-tool"
      failonerror="true">
    <arg value="--version"/>
    <arg value="${release.version}"/>
    <arg value="--artifact"/>
    <arg file="dist/app.jar"/>
</exec>
```

In the example, `publish-tool` is a hypothetical tool name: replace it with the project's real tool and ensure it is installed on the runner. `<arg value="..."/>` passes a single argument; `<arg file="..."/>` passes an argument as a file path under Ant rules. This avoids shell re-interpretation of argument strings, yet **does not eliminate the need to validate parameters and execution privileges**: the receiving tool may still have its own syntax, options, or behaviors requiring control.

Do not accept arbitrary executable names, hostnames, or publish URLs via `-D` if the pipeline should publish only to specific places. Instead, map a validated environment code (such as `staging`) to a fixed endpoint configured in the CI environment.

Credentials and tokens should not be written directly in `build.xml` or printed via `<echo>`. When running with `-verbose`/`-debug` logs, check the risk of exposing properties, arguments, or credentials before saving/sharing.

## 12. What Else Should Preflight Check?

Beyond parameter values, other prerequisites can be checked before modifying data:

**Input source exists.**

```xml
<available file="src/main/java"
           type="dir"
           property="source.present"/>
<fail unless="source.present"
      message="Missing src/main/java"/>
```

**Artifact has been built.**

```xml
<available file="dist/app.jar"
           type="file"
           property="artifact.present"/>
<fail unless="artifact.present"
      message="Run package before publishing"/>
```

**No destination collision.**

```xml
<available file="dist/published/app-1.2.3.jar"
           type="file"
           property="published.exists"/>
<fail if="published.exists"
      message="Artifact version already exists"/>
```

**External tool is available.** You can run a `check-tool` target invoking `--version` on a fixed executable with `failonerror="true"`, or use an environment-appropriate check. If the tool is absent, stop before the actual release step.

**Tests have succeeded.** Typically the release target should depend on a thoroughly defined test target (such as `verify`), rather than merely checking that a `.jar` file exists. An existing artifact could be leftover output from an earlier build.

**Production channels have separate permissions.** A property passing validation does not substitute for CI, secret store, deployment environment, or artifact repository permissions. For production, approvals and release system policies must be maintained independently.

## 13. Testing Invalid Inputs Without Causing Side Effects

A safe build needs clear error messages when users supply:

| Situation | Example Value | Expected Result |
| --- | --- | --- |
| Missing cleanup scope | `-Dclean.scope` omitted | Stop before `delete` |
| Invalid cleanup scope | `-Dclean.scope=all` | Stop without deleting |
| Wrong release confirmation | `-Drelease.confirm=false` | Stop before package/publish |
| Missing version | `-Drelease.version` omitted | Stop with syntax guidance |
| Version with path characters | `-Drelease.version=../temp` | Stop before forming artifact name |
| Unlisted channel | `-Drelease.channel=other` | Stop before selecting endpoint |
| Missing artifact | `package` not yet run | Stop before upload task |
| Destination already exists | Version already released | Stop to avoid overwriting |

Commands allowing users to observe validation outcomes in the example:

```bash
ant -f build.xml clean-generated
ant -f build.xml -Dclean.scope=all clean-generated
ant -f build.xml -Drelease.confirm=false -Drelease.version=1.2.3 publish-local
ant -f build.xml -Drelease.confirm=RELEASE -Drelease.version=../tmp publish-local
```

These commands illustrate inputs that should be rejected by a buildfile containing the corresponding validation targets. Do not test dangerous behaviors on an unprotected buildfile. During buildfile development, use a temporary project copy or pure-check `validate-*` targets to observe messages before permitting real operations.

When an error occurs, users need to know the **property name**, **valid values**, and **a sample command**. Example:

```text
BUILD FAILED
Invalid release.version: expected MAJOR.MINOR.PATCH

Example:
  ant -f build.xml -Drelease.confirm=RELEASE -Drelease.version=1.2.3 publish-local
```

Clear messages reduce the habit of guessing values or disabling validation just to get the build moving.

## 14. Limits of Validation Inside an Ant Buildfile

XML conditions help prevent common configuration mistakes, but should not be viewed as a complete security mechanism:

- **Properties can be passed externally.** Default values in `build.xml` are not immutable constants. Check the exact values used for deletion/writing.
- **Path correctness depends on the filesystem.** Symlinks, relative paths, canonical paths, case sensitivity, and permissions can cause an apparently valid string to resolve outside expected locations.
- **Races can occur between check and write.** Two concurrent processes or another actor can alter files after `<available>` runs.
- **Property confirmation does not replace authorization.** Anyone able to run the command with `-Drelease.confirm=RELEASE` can supply that value; CI, artifact repositories, and deployment environments must enforce separate authorization.
- **Success messages do not guarantee releasing the right content.** Verify versions, checksums/signatures if required by process, test reports, and artifact provenance.
- **The buildfile itself can be modified.** If an untrusted user or actor can edit buildfiles/scripts and run them with sensitive credentials, a few conditions inside the buildfile are not a strong enough barrier. Protect branches, pipelines, and release environment secrets.

Therefore, validation should be understood as a **layer for mistake prevention and expressing an input contract**. It complements access control, change review, isolated CI environments, and receiving repository policies.

## 15. Organizing Targets for Safety and Maintainability

A readable structure typically has three layers:

```text
                    [CLI/CI Parameters]
                              |
                      validate-input
                              |
                +-------------+-------------+
                |             |             |
          validate-clean  validate-write  validate-release
                |             |             |
            delete task    write task      package + publish
                |             |             |
             build/*       build/*       dist/ / repository
```

Meaning of the diagram: **every side-effecting operation passes through its relevant checks before executing**. Delete targets do not need release confirmation, while release targets must satisfy stricter conditions than ordinary build targets.

Useful conventions:

1. Set the default target to `help` or a low-risk build target; avoid defaulting to delete or deploy.
2. Name validation targets specifically: `validate-clean`, `validate-output`, `validate-release`.
3. Use `depends` so validation precedes data-modifying targets; keep in mind targets can be invoked directly.
4. Restrict environment choices and cleanup scopes to an allowlist; avoid accepting arbitrary absolute paths.
5. Separate source data, temporary build files, artifacts, and release areas into clear directory trees.
6. Avoid printing secrets in logs; let credentials be managed by the runner or release system.
7. Stop the build with `<fail>` immediately when conditions are unsatisfied, with a message showing how to fix parameters.

## 16. Conclusion

In Apache Ant, **input parameter validation must occur before delete, write, and publish operations**. Checking only that a property exists is insufficient: validate value, allowed scope, file state, artifacts, and target-specific preconditions. A simple and reliable design is selecting scope or channel names from an allowlist, mapping them to fixed destinations, using `validate-*` targets with `<condition>` and `<fail>`, and only then running side-effecting tasks.

For release operations, `-D` validation is only part of the workflow. Runner privileges, approvals, testing, and artifact repository policies continue to govern whether the operation is permitted and safe. A buildfile that states these conditions clearly helps users know what to provide, helps CI fail fast on bad data, and reduces the risk of unwanted modifications.
