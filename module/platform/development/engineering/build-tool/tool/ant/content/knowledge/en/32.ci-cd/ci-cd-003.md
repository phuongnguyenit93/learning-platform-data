# Non-Interactive Builds with `-noinput` and Environment Properties in Apache Ant

A manually run build may pause to ask: “Enter release version”, “Choose environment”, or “Are you sure you want to continue?”. In a **CI/CD** system, nobody sits at a terminal to type answers. If a build stops waiting for keyboard input, the job can hang, hit a timeout, or fall back to an inappropriate default. A sound pipeline must know **all required inputs before execution**, fail immediately if any are missing, and return a clear result to the CI system.

In **Build Tool Ant → CI/CD**, the two central mechanisms are:

- The `ant -noinput` option: forbids interactive input prompts coordinated by Ant.
- **Ant properties** supplied upfront via `-D`, `-propertyfile`, or OS environment variables: allow jobs to run with explicit configuration without manual prompts.

This topic also covers validating required properties, precedence across configuration sources, protecting secrets, handling child tools that might request interactive input, and writing repeatable pipelines.

## 1. Why Interactive Builds Are Unsuitable for CI/CD

Consider this Ant target:

```xml
<project name="legacy-demo" default="release">
    <target name="release">
        <input message="Enter release version:"
               addproperty="release.version"/>
        <echo message="Processing version ${release.version}"/>
    </target>
</project>
```

Running:

```bash
ant release
```

can display a prompt and wait for the user to supply `release.version`. While convenient for manual runs, this is unreliable for jobs running on runners, containers, or automated schedules. A job without an interactive terminal may fail or hang until it times out.

When running:

```bash
ant -noinput release
```

Ant disallows interactive input prompts. If the target still needs an unanswered prompt, the input operation cannot proceed as it would in a user's terminal and the build fails, rather than waiting for someone to respond.

With `<input addproperty="release.version"/>`, Ant skips the prompt if the required property **is already set**. The value can be passed on invocation:

```bash
ant -noinput -Drelease.version=1.4.2 release
```

This is a compatibility approach for legacy builds. For new CI builds, move property validation into a dedicated target and avoid `<input>` altogether in automated flows.

### Exact Scope of `-noinput`

| Situation | What Does `-noinput` Mean? |
|---|---|
| Ant `<input>` task needs to prompt the user | Ant disallows interaction and fails when no suitable answer is set |
| Input already supplied as a property before calling the target | Prompts bound to that property may be skipped, depending on target design |
| Property is undefined | `-noinput` does not synthesize a value or pick a default |
| Task invokes `git`, `ssh`, scripts, or external tools via `<exec>` | Child tools have their own stdin handling; configure non-interactive mode per tool |
| Task needs credentials, deploy permissions, or environment approval | `-noinput` does not replace secret management or approval gates |
| Process hangs or waits on network | CI still needs timeouts and job cancellation |

Therefore, `-noinput` is an **anti-interaction guardrail** at the Ant level, not an option that automatically answers “yes” to every prompt.

## 2. What Are Ant Properties and Where Do They Come From?

Ant properties are name–value pairs referenced as `${property.name}`. They separate **build logic** in `build.xml` from values that vary per run such as version, profile, output path, or service URL.

| Value Source | Syntax | Suitable Role |
|---|---|---|
| Command line | `-Dbuild.version=1.4.2` | Specify run-specific CI metadata |
| File loaded at startup | `-propertyfile ci.properties` | Supply a group of settings for a job |
| File loaded in script | `<property file="build.properties"/>` | Set shared project defaults |
| Environment | `<property environment="env"/>` | Import CI-provided variables |
| Script default | `<property name="build.profile" value="dev"/>` | Provide safe defaults when no higher-precedence source sets it |
| Java system property | Such as `${java.version}` | JVM metadata accessible to Ant |

In Java/Ant projects, properties do not behave like mutable variables in typical programming languages. **A property set earlier generally keeps its value for the rest of the build**. Consequently, loading order matters greatly.

## 3. Passing Properties with `-D` When Invoking Ant

Example:

```bash
ant -noinput -Dbuild.version=1.4.2 -Dbuild.profile=ci package
```

In the Ant file:

```xml
<project name="args-demo" default="package">
    <target name="package">
        <echo message="Version: ${build.version}"/>
        <echo message="Profile: ${build.profile}"/>
    </target>
</project>
```

Ant uses `1.4.2` and `ci` respectively. If `build.xml` contains `<property name="build.profile" value="dev"/>`, the value from `-Dbuild.profile=ci` takes precedence.

Quote appropriately when values contain spaces:

```bash
# Bash
ant -noinput "-Drelease.label=Candidate 1" package
```

```powershell
# PowerShell
ant -noinput "-Drelease.label=Candidate 1" package
```

**Do not use `-Dsecret=...` to pass tokens or passwords when safer mechanisms exist.** Command-line values can appear in shell history, job logs, or process-inspection tools. `-D` is suited for non-sensitive metadata: version, profile, artifact name, config path, or branch name.

### Do Not Confuse `-D` with Environment Variables

The command:

```bash
ant -Dbuild.version=1.4.2 package
```

sets an **Ant property** named `build.version`. It does not create a new OS environment variable named `BUILD_VERSION` for child processes. If a child tool expects a specific environment variable, pass it using the tool's mechanism or `<exec><env .../></exec>`; do not assume Ant properties automatically become environment variables.

## 4. Loading Properties from a File with `-propertyfile`

Suppose there is a file `config/ci.properties`:

```properties
build.version=1.4.2
build.profile=ci
artifact.name=sample
```

Run:

```bash
ant -noinput -propertyfile config/ci.properties package
```

To override only the version for a single run:

```bash
ant -noinput -propertyfile config/ci.properties \
    -Dbuild.version=1.4.3 package
```

Here, `-Dbuild.version=1.4.3` **takes precedence over** `build.version=1.4.2` in `config/ci.properties`. This allows keeping common settings in a file while CI overrides run-specific metadata.

### Distinguishing Two Ways to Read Property Files

These two forms are processed at different times:

```bash
ant -propertyfile config/ci.properties package
```

```xml
<property file="config/ci.properties"/>
```

The `-propertyfile` option is processed by Ant at startup. The `<property file="..."/>` task is executed in the order it appears in the build file. With `<property file>`, a nonexistent file may be silently skipped without failing the build at standard log levels. Hence **mandatory inputs** must still be validated in a validation target rather than assuming loading a property file guarantees they exist.

Property files follow `java.util.Properties` format, not YAML. For Windows paths, note that `\` can be interpreted as an escape character:

```properties
output.dir=build/dist
# If backslashes must be written in a value:
legacy.dir=C:\\workspace\\legacy
```

If a configuration file holds sensitive data, have CI provision it via secret management with restricted permissions and never commit it to the repository.

## 5. Reading Environment Variables with `<property environment="env"/>`

CI platforms commonly provide information like commit SHA, run ID, branch name, or deployment environment via environment variables. Ant can import them:

```xml
<project name="env-demo" default="show-context">
    <property environment="env"/>

    <target name="show-context">
        <echo message="Version: ${env.CI_BUILD_VERSION}"/>
        <echo message="Profile: ${env.BUILD_PROFILE}"/>
    </target>
</project>
```

In Bash:

```bash
CI_BUILD_VERSION=1.4.2 BUILD_PROFILE=ci \
    ant -noinput show-context
```

In PowerShell:

```powershell
$env:CI_BUILD_VERSION = "1.4.2"
$env:BUILD_PROFILE = "ci"
ant -noinput show-context
```

In Windows Command Prompt:

```bat
set "CI_BUILD_VERSION=1.4.2"
set "BUILD_PROFILE=ci"
ant -noinput show-context
```

`<property environment="env"/>` creates Ant properties prefixed with `env.`. For example, the OS variable `CI_BUILD_VERSION` becomes `env.CI_BUILD_VERSION` in Ant, **not automatically `build.version`**. To keep targets independent of CI-platform variable names, map them explicitly:

```xml
<property environment="env"/>

<condition property="build.version"
           value="${env.CI_BUILD_VERSION}">
    <isset property="env.CI_BUILD_VERSION"/>
</condition>
```

If `-Dbuild.version=1.4.3` was already passed, the command-line property is preserved. Otherwise, `<condition>` sets `build.version` from the environment variable.

**Ant property names are case-sensitive.** On Windows, environment variable names may appear with varying casing depending on the host; do not assume `env.Path` and `env.PATH` are the same Ant property. For team-defined variables, choose consistent uppercase names such as `CI_BUILD_VERSION` and `BUILD_PROFILE`.

## 6. Designing Intentional Configuration Precedence

Because Ant properties are generally immutable, sources must be ordered with explicit precedence.

A common contract:

```text
High precedence
  1. -D on the Ant command line
  2. -propertyfile for the CI run
  3. Environment variables mapped to canonical properties
  4. build.properties committed in the repository
  5. Safe defaults in build.xml
Low precedence
```

Example:

```xml
<property environment="env"/>

<condition property="build.version"
           value="${env.CI_BUILD_VERSION}">
    <isset property="env.CI_BUILD_VERSION"/>
</condition>

<condition property="build.profile"
           value="${env.BUILD_PROFILE}">
    <isset property="env.BUILD_PROFILE"/>
</condition>

<property file="build.properties"/>
<property name="build.profile" value="dev"/>
```

Thus, if `-Dbuild.version` is provided, it wins. Otherwise, Ant takes the environment variable if set. If not set, it falls back to `build.properties`. The default `dev` is used only when `build.profile` was not set by any earlier source.

Do not write it backwards:

```xml
<!-- Incorrect precedence: dev is already set first. -->
<property name="build.profile" value="dev"/>
<condition property="build.profile"
           value="${env.BUILD_PROFILE}">
    <isset property="env.BUILD_PROFILE"/>
</condition>
```

Here `<condition>` cannot overwrite the default set beforehand. The “first value usually wins” rule should be decided **before implementing the pipeline**, avoiding cases where CI exports the right variable yet the build still uses the local profile.

## 7. Validating Mandatory Properties and Failing Fast

In many contexts, an undefined property leaves `${missing.property}` unexpanded as a literal string instead of becoming empty. If that expression is used in an artifact filename or URL, the build can produce wrong outputs whose cause is discovered very late.

Avoid:

```xml
<target name="publish">
    <echo message="Publishing ${release.version} to ${deploy.target}"/>
    <!-- Subsequent tasks may use undefined values. -->
</target>
```

Validate early instead:

```xml
<target name="validate-input">
    <fail unless="release.version"
          message="Missing release.version: pass -Drelease.version=..."/>
    <fail unless="deploy.target"
          message="Missing deploy.target: pass -Ddeploy.target=..."/>
</target>
```

However, `<fail unless="..."/>` mainly checks **whether the property exists**, which is not enough to reject empty or whitespace-only strings.

Stronger check example:

```xml
<condition property="build.version.nonblank">
    <and>
        <isset property="build.version"/>
        <not>
            <equals arg1="${build.version}" arg2="" trim="true"/>
        </not>
    </and>
</condition>

<fail unless="build.version.nonblank"
      message="build.version is required and must not be blank"/>
```

If a version appears in a filename, validate its **format** to prevent slashes, control characters, or invalid characters. Example artifact naming rule:

```xml
<condition property="build.version.valid">
    <and>
        <isset property="build.version"/>
        <matches string="${build.version}"
                 pattern="^[0-9A-Za-z][0-9A-Za-z._-]*$"/>
    </and>
</condition>

<fail unless="build.version.valid"
      message="build.version allows only letters, digits, dots, underscores, or hyphens"/>
```

This regex rule is a **filename policy example**, not a SemVer definition. Projects may enforce SemVer or another release naming rule as long as CI and local are consistent.

For deployment environments, use an allowlist of permitted values:

```xml
<condition property="build.profile.valid">
    <or>
        <equals arg1="${build.profile}" arg2="ci"/>
        <equals arg1="${build.profile}" arg2="release"/>
    </or>
</condition>
<fail unless="build.profile.valid"
      message="build.profile must be ci or release"/>
```

When data is missing or invalid, stop **before compiling, packaging, or releasing**, instead of picking a fallback that could cause unintended side effects.

## 8. Complete Ant Project for Non-Interactive CI Builds

The following example uses only built-in Ant tasks. It reads a committed source file, adds non-sensitive metadata, and produces a ZIP. Version and profile can come from `-D`, `-propertyfile`, or environment variables. Because there are no prompts, it works cleanly with `-noinput`.

### Structure

```text
ant-ci-demo/
├── build.xml
├── build.properties
├── src/
│   └── message.txt
└── build/                  # Generated, do not commit
```

**`build.properties`**:

```properties
artifact.name=ant-ci-demo
build.profile=dev
```

**`src/message.txt`**:

```text
Hello from an unattended Ant build.
```

**`build.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-ci-demo" default="package" basedir=".">
    <!-- Environment -> env.* -->
    <property environment="env"/>

    <!-- Existing -D and -propertyfile still take precedence. -->
    <condition property="build.version"
               value="${env.CI_BUILD_VERSION}">
        <isset property="env.CI_BUILD_VERSION"/>
    </condition>

    <condition property="build.profile"
               value="${env.BUILD_PROFILE}">
        <isset property="env.BUILD_PROFILE"/>
    </condition>

    <!-- Repository config and non-sensitive defaults. -->
    <property file="build.properties"/>
    <property name="artifact.name" value="ant-ci-demo"/>
    <property name="build.profile" value="dev"/>

    <property name="build.dir" location="build"/>
    <property name="stage.dir" location="${build.dir}/stage"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="validate-ci">
        <condition property="build.version.valid">
            <and>
                <isset property="build.version"/>
                <matches string="${build.version}"
                         pattern="^[0-9A-Za-z][0-9A-Za-z._-]*$"/>
            </and>
        </condition>
        <fail unless="build.version.valid"
              message="Missing or invalid build.version. Pass -Dbuild.version=... or CI_BUILD_VERSION."/>

        <condition property="build.profile.valid">
            <or>
                <equals arg1="${build.profile}" arg2="ci"/>
                <equals arg1="${build.profile}" arg2="release"/>
            </or>
        </condition>
        <fail unless="build.profile.valid"
              message="build.profile must be ci or release."/>
    </target>

    <target name="prepare" depends="validate-ci">
        <mkdir dir="${stage.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="package" depends="prepare">
        <copy todir="${stage.dir}">
            <fileset dir="src"/>
        </copy>

        <!-- Write non-sensitive metadata only. -->
        <echo file="${stage.dir}/build-info.properties">version=${build.version}
profile=${build.profile}</echo>

        <zip destfile="${dist.dir}/${artifact.name}-${build.version}.zip"
             basedir="${stage.dir}"/>
        <echo message="Created ${artifact.name}-${build.version}.zip"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
```

In this build:

- `validate-ci` verifies version and profile before creating artifacts. When missing or invalid, Ant fails immediately.
- `build.version` has no fake default. CI must supply a real value tied to the run.
- `build.profile=dev` is the local default identifier; the CI flow's `package` target only accepts `ci` or `release`.
- `-D` and `-propertyfile` can override. Otherwise, `<condition>` reads the environment, followed by the project file and defaults.
- The `package` step only writes data from `src/` and allowed metadata. It writes no tokens or secret configuration into the artifact.
- `clean` deletes old outputs so each build does not rely on leftover files.

Run with `-D`:

```bash
ant -noinput -Dbuild.version=1.4.2 -Dbuild.profile=ci clean package
```

Output:

```text
build/
├── stage/
│   ├── message.txt
│   └── build-info.properties
└── dist/
    └── ant-ci-demo-1.4.2.zip
```

Run with environment variables (Bash):

```bash
CI_BUILD_VERSION=2.0.0 BUILD_PROFILE=ci \
    ant -noinput clean package
```

Run with environment variables (PowerShell):

```powershell
$env:CI_BUILD_VERSION = "2.0.0"
$env:BUILD_PROFILE = "ci"
ant -noinput clean package
```

Run with `-propertyfile`:

```properties
# ci-run.properties provided by CI:
build.version=2.0.0-rc1
build.profile=release
artifact.name=ant-ci-demo
```

```bash
ant -noinput -propertyfile ci-run.properties clean package
```

If you run `ant -noinput -Dbuild.profile=ci clean package` without providing a version from any source, `validate-ci` fails: no user prompt, no fabricated default version.

## 9. Migrating Targets Using `<input>` to Safe CI Targets

A legacy build might prompt for both environment and confirmation:

```xml
<target name="publish">
    <input message="Deployment environment?"
           validargs="staging,production"
           addproperty="deploy.environment"/>
    <input message="Continue? yes/no"
           validargs="yes,no"
           addproperty="deploy.confirm"/>
    <!-- Actual deployment operations. -->
</target>
```

If CI passes `-Ddeploy.environment=staging -Ddeploy.confirm=yes`, both prompts may be skipped. However, that **does not mean values supplied via `-D` were checked against `validargs`**. The build needs to validate properties directly so both manual and CI inputs obey the same rules.

Shared target example:

```xml
<project name="deployment-gate" default="validate-deploy">
    <target name="validate-deploy">
        <condition property="deploy.environment.valid">
            <or>
                <equals arg1="${deploy.environment}"
                        arg2="staging"/>
                <equals arg1="${deploy.environment}"
                        arg2="production"/>
            </or>
        </condition>
        <fail unless="deploy.environment.valid"
              message="deploy.environment must be staging or production"/>

        <condition property="deploy.confirm.valid">
            <equals arg1="${deploy.confirm}" arg2="yes"/>
        </condition>
        <fail unless="deploy.confirm.valid"
              message="deploy.confirm=yes is required to continue"/>
    </target>

    <!-- Illustrates the validation gate only; performs no deployment. -->
    <target name="deploy" depends="validate-deploy">
        <echo message="Deployment inputs are valid."/>
    </target>

    <!-- Interactive path separated for local manual runs. -->
    <target name="ask-and-deploy">
        <input message="Deployment environment?"
               validargs="staging,production"
               addproperty="deploy.environment"/>
        <input message="Continue? yes/no"
               validargs="yes,no"
               addproperty="deploy.confirm"/>
        <antcall target="deploy"/>
    </target>
</project>
```

CI calls the non-interactive target directly:

```bash
ant -noinput -Ddeploy.environment=staging \
    -Ddeploy.confirm=yes deploy
```

This is only a validation gate example, **not a production release workflow**. Passing `deploy.confirm=yes` does not replace deployment permissions, environment approval policies, and CI platform access controls. Real targets must separate validation from external side effects.

### Why Not Pipe `yes` to Every Prompt?

Piping `yes` or fixed strings to stdin can silently answer new prompts added after script changes. It can also automatically confirm the wrong action. For CI, the safer approach is knowing exactly **which data is permitted**, passing it via properties, and validating before acting.

## 10. External Tools Can Still Prompt for Input

`-noinput` governs Ant's own input handling; **it does not automatically govern every child process** Ant invokes. For example:

```xml
<target name="fetch">
    <exec executable="git" failonerror="true">
        <arg value="fetch"/>
        <arg value="origin"/>
    </exec>
</target>
```

If the Git remote requires credentials that the runner lacks, Git or its credential helper may try to open its own prompt. This must be handled during environment setup or via flags on the tool itself.

Git example in CI:

```xml
<target name="fetch">
    <exec executable="git"
          dir="${basedir}"
          failonerror="true">
        <env key="GIT_TERMINAL_PROMPT" value="0"/>
        <arg value="fetch"/>
        <arg value="origin"/>
    </exec>
</target>
```

`GIT_TERMINAL_PROMPT=0` tells Git not to prompt on the terminal when credentials are missing; it **does not supply credentials**. CI must still grant repository access through an appropriate mechanism.

Other external tools require their own handling:

| Tool | Potential Issue | Fix |
|---|---|---|
| `ssh` | Prompts for host key confirmation or password | Pre-populate known hosts, authentication, and batch mode |
| Package managers | Prompts to confirm installs or choose repositories | Use tool-supported non-interactive flags |
| Shell/Python scripts | Uses `read` or `input()` | Pass CLI arguments, environment variables, or config files |
| Signing tools | Prompts for passphrase/credentials | Supply secrets securely, restrict permissions, prevent logging |
| Git/HTTP clients | Hangs waiting for credentials or network | Configure credentials, timeouts, and retry policies |

In Ant, use `failonerror="true"` on `<exec>` whenever a non-zero child exit code must fail the pipeline. Ignoring child tool errors can cause CI to report success even when a critical step failed.

## 11. Properties Containing Secrets: Validate Without Exposing Values

Some CI jobs need tokens or passwords. Typically the CI platform stores secrets in a controlled vault and injects them as environment variables for the step that needs them. Ant can inspect those variables:

```xml
<property environment="env"/>

<target name="validate-secret">
    <fail unless="env.DEPLOY_TOKEN"
          message="Missing DEPLOY_TOKEN in CI environment"/>
</target>
```

This example only checks existence. A variable that is set to an empty string still passes an existence check. When a required token must be non-empty:

```xml
<condition property="deploy.token.present">
    <and>
        <isset property="env.DEPLOY_TOKEN"/>
        <not>
            <equals arg1="${env.DEPLOY_TOKEN}" arg2="" trim="true"/>
        </not>
    </and>
</condition>
<fail unless="deploy.token.present"
      message="Missing DEPLOY_TOKEN or token is empty"/>
```

Key precautions:

1. Scope secrets strictly to the job/step that needs them; do not expose release credentials to untrusted code or pull requests.
2. Avoid `<echo message="${env.DEPLOY_TOKEN}"/>` and `<echoproperties/>` in jobs with secrets.
3. Never embed tokens in artifact names, manifests, ZIP/JAR archives, reports, or uploaded metadata.
4. Do not let wrapper scripts print full command lines containing secrets, even when debugging with `-debug` or `-verbose`.
5. If a temporary file containing a secret must be written, use a temp path, strict file permissions, and runner cleanup.
6. Still validate environment variable inputs before using them in URLs, filenames, or command arguments, especially if derived from untrusted inputs.

Not every environment variable is secret: `CI_BUILD_VERSION` is usually just metadata. However, **using the `env.*` namespace does not automatically mask or protect secrets**.

### Avoid Turning Untrusted Inputs into Shell Commands

Avoid:

```xml
<property environment="env"/>
<exec executable="sh">
    <arg value="-c"/>
    <arg value="${env.CI_CUSTOM_COMMAND}"/>
</exec>
```

If `CI_CUSTOM_COMMAND` comes from data someone else can influence, it poses an arbitrary shell execution risk. Instead, keep the executable name fixed and pass validated parameters as separate `<arg>` elements.

## 12. Ant's `-D` and Java System Properties Are Not the Same

In CI environments, distinguish three mechanisms:

- `ant -Dbuild.version=1.4.2` creates an **Ant property** for `build.xml` to use.
- The Ant launcher's `ANT_OPTS` variable passes options to the **JVM running Ant**, such as `-Xmx1g`.
- Certain Ant components or libraries require an actual **Java system property**. Those must be supplied to the JVM, not merely via Ant's `-D` CLI argument.

For example, in a legacy build that must receive answers via `PropertyFileInputHandler`, you can use:

```bash
ANT_OPTS="-Dant.input.properties=/ci/input-answers.properties" \
  ant -inputhandler \
      org.apache.tools.ant.input.PropertyFileInputHandler \
      legacy-target
```

Here `ant.input.properties` is a **Java system property** holding the path to the answers file. The handler looks up answers by prompt text; if a valid entry is missing, it fails. Simply running `ant -Dant.input.properties=...` is not equivalent to setting the Java system property the handler expects.

This is a **legacy compatibility workaround**, distinct from the recommended approach for new CI pipelines: convert prompts into explicit properties, validate inputs, and run with `-noinput`. Do not mix both strategies haphazardly or assume every InputHandler behaves identically.

## 13. GitHub Actions Pipeline Example

A pipeline can be divided into four stages: check out source, provision toolchain, supply properties, run Ant non-interactively, and store artifacts on success.

```mermaid
flowchart TD
    A["Checkout source"] --> B["Provision JDK, Ant, and dependencies"]
    B --> C["CI supplies version/profile and required secrets"]
    C --> D["ant -noinput ..."]
    D --> E{"Inputs valid?"}
    E -->|No| F["Fail with non-0 exit code"]
    E -->|Yes| G["Build / test / package"]
    G --> H{"Steps succeeded?"}
    H -->|No| F
    H -->|Yes| I["Save artifact and publish if permitted"]
```

Example workflow for `ant-ci-demo`:

```yaml
name: Ant CI

on:
  push:
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant
          ant -version

      - name: Build without prompts
        env:
          CI_BUILD_VERSION: 1.0.${{ github.run_number }}
          BUILD_PROFILE: ci
        run: ant -noinput -f build.xml clean package

      - name: Upload artifact
        uses: actions/upload-artifact@v4
        with:
          name: ant-ci-output
          path: build/dist/*.zip
          if-no-files-found: error
```

Key takeaways:

- `CI_BUILD_VERSION` and `BUILD_PROFILE` are declared on the step that needs them. Ant sees them when launched.
- `ant -noinput` prevents Ant-handled interactive prompts.
- If `validate-ci` or `package` errors, the build step fails and the workflow will not proceed to the normal upload step.
- `if-no-files-found: error` prevents silently storing an empty artifact without warning.
- Installing via the OS package manager is an easy-to-follow example. For stricter build reproducibility, **pin the Ant version** using a managed image or toolchain rather than pulling the newest distro package.
- This is a **packaging** workflow, not a production deployment. Deploy permissions and approvals belong to a separate flow.

On other CI platforms, the idea stays the same: map runner-provided variables to canonical names like `CI_BUILD_VERSION` and `BUILD_PROFILE`, then invoke Ant with the same arguments.

### Keeping the Same Command Locally and in CI

Developers can simulate CI behavior locally:

```bash
ant -noinput -Dbuild.version=1.0.5 -Dbuild.profile=ci \
    clean package
```

If this command still asks for user input, reads files from a personal home directory, or depends on undeclared IDE steps, fix those issues before moving it to a runner. For real Java projects, also pin JDK, Ant, dependencies, encoding, and output directories to minimize environmental drift.

## 14. Common Issues When Moving to Non-Interactive Mode

| Symptom | Possible Cause | Fix |
|---|---|---|
| Job hangs at “Enter value” | `<input>` or an external tool is reading stdin | Remove prompts from CI; pass properties and enable `-noinput` |
| Ant errors about input handler | Target requires input in non-interactive mode | Locate the prompting task; validate and pass inputs upfront |
| Generated file is named `${build.version}` | Property is undefined | Use `<isset>`, `<condition>`, `<fail>` before referencing |
| CI variable exists but `${env.CI_BUILD_VERSION}` is unexpanded | Missing `<property environment="env"/>` or wrong variable name | Load the namespace and verify exact spelling/casing |
| `-Dbuild.profile=ci` has no expected effect | Target reads another property directly, e.g., `env.BUILD_PROFILE` | Standardize target properties and mapping logic |
| Environment variable exists but is empty | CI did not populate the value/secret | Check for blank strings, not just `<isset>` |
| Property in file is ignored | Wrong path, wrong key, or file loaded in wrong order | Check source, load order, and validation |
| Child tool fails yet CI stays green | `<exec>` does not fail on non-zero exit code | Set `failonerror="true"` and propagate failures to the runner |
| Git/SSH hangs waiting for credentials | Child tool is still prompting | Provide credentials and enable batch/non-interactive flags |
| Secret appears in logs | Passed via `-Dsecret=...`, `<echo>`, or verbose/debug | Scope secrets properly and never print values |
| Build succeeds but artifacts differ across runners | Dynamic toolchain/dependencies or unclear inputs | Control environment, dependency sources, and versions |

### Distinguishing Easily Confused Names

```text
build.version
BUILD_VERSION
env.BUILD_VERSION
env.CI_BUILD_VERSION
```

These are **four distinct Ant properties**. If the shell exports `CI_BUILD_VERSION=1.4.2` and the build loads `<property environment="env"/>`, Ant sees `env.CI_BUILD_VERSION`. Map it so targets can reference `build.version`, or pass `-Dbuild.version=1.4.2` directly.

### `-quiet` and `-silent` Do Not Replace `-noinput`

`-quiet` / `-silent` only alter logging verbosity; they do not disable interactive prompts. Conversely, `-noinput` does not hide logs or mask secrets. CI should keep error logs clear while avoiding printing sensitive values.

### Never Ignore Exit Codes

Successful builds typically exit with `0`; build failures exit non-zero so CI detects them. Never wrap Ant in a script that swallows errors, such as in Bash:

```bash
# Avoid: forces the step to succeed even when Ant fails.
ant -noinput package || true
```

For child tools, use `failonerror="true"` where appropriate and let the runner receive Ant's unmodified error status. For release flows, verify that build/test/package succeeded before performing external changes.

## 15. Design Rules Applicable to Every Ant Pipeline

1. **Declare every mandatory input.** Version, profile, artifact path, endpoints, and system settings must have explicit sources.
2. **Use a single precedence order.** For example: `-D` → `-propertyfile` → environment → repository property file → default. Never set defaults first expecting later sources to overwrite them.
3. **Validate early and thoroughly.** Distinguish “property unset”, “set but empty”, and “set but invalid”.
4. **CI never calls prompting targets.** Run `ant -noinput`, separating interactive targets if manual local use truly needs them.
5. **Child tools must also run in batch mode.** For Git, SSH, scripts, and package managers, configure non-interactive flags and explicit timeouts.
6. **Never leak secrets.** Supply secrets through CI vaults scoped strictly where needed, never via command lines, logs, or artifacts.
7. **Propagate errors to CI.** When Ant or an external tool fails, the job must stop in a failed state—never swallowed by a wrapper script.
8. **Control the toolchain as well.** Avoiding prompts only solves automation. Stable parity between local and CI also requires pinning JDK, Ant, dependencies, and environment settings.

A practical litmus test is: **if the pipeline triggers on a brand-new runner at midnight, are every value Ant and its child tools need already supplied and validated before use?** When the answer is yes, `ant -noinput ...` ensures the build executes from declared configuration, fails clearly when inputs are missing, and never depends on an operator sitting at the keyboard.

## References

- [Apache Ant Manual — Running Apache Ant](https://ant.apache.org/manual/running.html): `-noinput`, `-D`, `-propertyfile` options and return codes.
- [Apache Ant Manual — Property Task](https://ant.apache.org/manual/Tasks/property.html): properties from files, environment, loading order, and immutability.
- [Apache Ant Manual — Input Task](https://ant.apache.org/manual/Tasks/input.html): prompts, `addproperty`, and skipping prompts when a property is already set.
- [Apache Ant Manual — InputHandler](https://ant.apache.org/manual/inputhandler.html): how Ant handles input and `PropertyFileInputHandler` for legacy builds.
