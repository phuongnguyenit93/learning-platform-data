# Collecting Parameters with `input` and Designing Non-Interactive Mode

An Ant build sometimes needs the runner to supply information before performing work: choosing a deployment environment, choosing a packaging variant, confirming an operation, or entering an input path. For someone running Ant directly in a terminal, the `input` task can display a prompt and receive an answer. However, when the build runs in CI, scheduled scripts, or a headless server without an interactive user, waiting for input can cause the job to hang or fail.

Good design distinguishes two operating modes:

- **Interactive mode:** prompt the user when a decision or value is genuinely needed.
- **Non-interactive mode:** receive all parameters from the command line, property files, or environment configuration; validate them before running important steps.

Ant supports the `input` task for collecting data and the `property`, `condition`, `fail`, and `if`/`unless` mechanisms for validating and controlling build flow. When combined properly, the same build file can serve both developer machines and automated pipelines.

## 1. Collecting Data from the Terminal with the `input` Task

### 1.1. Basic Syntax

The `input` task displays a message and stores the answer in a property:

~~~xml
<target name="choose-environment">
    <input message="Enter environment (dev/staging/prod):"
           addproperty="deploy.environment" />
    <echo message="Selected environment: ${deploy.environment}" />
</target>
~~~

When running the target in an interactive terminal:

~~~text
ant choose-environment
~~~

Ant displays the prompt, waits for the runner to enter a value, and assigns that value to the `deploy.environment` property. Subsequent targets can use this property to select configuration or decide build steps.

Main attributes of the `input` task:

| Attribute | Meaning |
|---|---|
| `message` | Prompt text displayed to the runner |
| `addproperty` | Name of the property that receives the answer |
| `validargs` | Comma-separated list of allowed values |

Property names should clearly describe the data being collected, such as `deploy.environment`, `package.variant`, or `test.profile`. Avoid overly generic names like `answer` or `value` when the build has multiple prompts.

### 1.2. Restricting Answers with `validargs`

If the answer is only allowed to be within a specific set of values, declare `validargs`:

~~~xml
<target name="choose-environment">
    <input message="Choose environment (dev/staging/prod):"
           addproperty="deploy.environment"
           validargs="dev,staging,prod" />
</target>
~~~

The runner can only enter one of the three values `dev`, `staging`, or `prod`. If a value outside the list is entered, the input handler may prompt again or handle it according to the policy of the active handler.

`validargs` is useful for closed-set choices such as environment, package type, or test mode. For free-form data such as paths or version strings, perform additional validation after receiving the value; do not treat the mere fact that a string was entered as proof that the string is valid.

### 1.3. If the Property Already Exists, `input` Does Not Prompt Again

Ant properties are immutable: once a property has been set, subsequent standard assignments do not overwrite that value. The `input` task also checks the target property; if the property already has a value, the task does not need to prompt the user again.

For example, the build file can receive the value from the command line:

~~~text
ant -Ddeploy.environment=staging choose-environment
~~~

When the `choose-environment` target runs, the `deploy.environment` property already exists, so `input` does not need to open a prompt. The same target can be used in a terminal and in a script if the value is supplied before the `input` task runs.

This behavior is very useful for reusing build files, but it must be clearly understood: if a default property is set before the `input` task, the prompt will be skipped.

~~~xml
<property name="deploy.environment" value="dev" />

<target name="choose-environment">
    <input message="Choose environment:"
           addproperty="deploy.environment"
           validargs="dev,staging,prod" />
</target>
~~~

In the example above, the property is already set to `dev` at the project level. The `input` task will not prompt the user. If the goal is always to prompt in interactive mode, do not set a default property before that `input` task. If the goal is to run automatically with a safe default, design explicit default and validation rules separately.

## 2. Organizing Parameters as Properties

### 2.1. Passing Values via the Command Line with `-D`

The `-Dname=value` option passes a property to Ant immediately upon startup:

~~~text
ant -Ddeploy.environment=staging deploy
~~~

Inside the build file, the property can be used via interpolation syntax:

~~~xml
<target name="deploy">
    <echo message="Deploy environment: ${deploy.environment}" />
    <!-- Deployment tasks using the selected configuration -->
</target>
~~~

Multiple properties can be passed at once:

~~~text
ant -Ddeploy.environment=staging -Dpackage.variant=full -Dskip.tests=false package
~~~

This approach fits CI because the pipeline can supply parameters explicitly without requiring an operator to type directly into the Ant process.

If values contain spaces or special characters, quoting rules depend on the shell being used. Quote values according to the syntax of PowerShell, `cmd.exe`, Bash, or the corresponding shell. Do not put passwords or tokens on the command line because they can appear in shell history, process lists, or pipeline logs.

### 2.2. Loading Configuration from a Property File

When there are many parameters, they can be stored in a properties file:

~~~properties
deploy.environment=staging
package.variant=full
test.profile=integration
~~~

Load the file using the command-line option:

~~~text
ant -propertyfile config/ci.properties deploy
~~~

Or load it from inside the build file:

~~~xml
<property file="config/build.properties" />
~~~

Property files are useful when a group of parameters is commonly used together, such as local, staging, or CI configurations. Maintain sample configuration files in the repository and provide real values from the deployment system or a secret store.

Property files should not contain plaintext secrets committed to the repository. For credentials, use the CI or deployment platform's secret management mechanism; only pass values into the build process in a controlled manner.

### 2.3. Reading Data from Environment Variables

Ant can expose environment variables as properties using the `environment` attribute:

~~~xml
<property environment="env" />
~~~

Then, the `DEPLOY_ENV` environment variable can be referenced with:

~~~xml
<echo message="Environment from OS: ${env.DEPLOY_ENV}" />
~~~

Example in a Linux/macOS shell:

~~~bash
export DEPLOY_ENV=staging
ant -noinput deploy
~~~

Example in PowerShell:

~~~powershell
$env:DEPLOY_ENV = "staging"
ant -noinput deploy
~~~

Loading environment variables does not automatically assign `DEPLOY_ENV` to the `deploy.environment` property. If the build needs a consistent property name, map it intentionally and check the case where the environment variable is unset. Do not silently use an empty value for an important operation.

## 3. Validating Parameters Before Executing Targets

### 3.1. Checking Required Properties

A deployment target needs to know the target environment. If the property is missing, the build should stop with a specific message:

~~~xml
<target name="validate-deploy-parameters">
    <fail unless="deploy.environment"
          message="Missing required property: deploy.environment" />
</target>

<target name="deploy" depends="validate-deploy-parameters">
    <echo message="Deploying to ${deploy.environment}" />
    <!-- Deployment tasks -->
</target>
~~~

When invoking `deploy` without providing `deploy.environment`, the validation target stops the build before running the deployment operation.

This approach fits non-interactive mode: instead of waiting for user input, the build requires the parameters to already exist and fails immediately if any are missing.

### 3.2. Checking That Values Belong to an Allowed List

Having a property exist does not guarantee a valid value. For example, `deploy.environment` could be an arbitrary string passed by the caller. Use `condition` to create a property marking valid values:

~~~xml
<target name="validate-deploy-parameters">
    <condition property="deploy.environment.valid">
        <or>
            <equals arg1="${deploy.environment}" arg2="dev" />
            <equals arg1="${deploy.environment}" arg2="staging" />
            <equals arg1="${deploy.environment}" arg2="prod" />
        </or>
    </condition>

    <fail unless="deploy.environment.valid"
          message="deploy.environment must be dev, staging or prod" />
</target>
~~~

If the value is not in the list, the `deploy.environment.valid` property is not created and the `fail` task stops the build.

When comparing strings, standardize letter casing. For example, `staging` and `STAGING` may not be treated as the same value without a normalization step. Define accepted spelling and apply it consistently across property files, pipelines, and build files.

### 3.3. Combining Required Checks and Value-Domain Checks

You can write the validation target in order so error messages are easy to understand:

~~~xml
<target name="validate-deploy-parameters">
    <fail unless="deploy.environment"
          message="Please provide -Ddeploy.environment=dev|staging|prod" />

    <condition property="deploy.environment.valid">
        <or>
            <equals arg1="${deploy.environment}" arg2="dev" />
            <equals arg1="${deploy.environment}" arg2="staging" />
            <equals arg1="${deploy.environment}" arg2="prod" />
        </or>
    </condition>

    <fail unless="deploy.environment.valid"
          message="Unsupported deploy.environment: ${deploy.environment}" />
</target>
~~~

Here, the missing-property error is reported first. If the property exists but its value is invalid, the second message reports the received value.

In a real project, you can add checks for other parameters such as `package.variant`, `release.version`, or input directory paths. Separate messages per parameter so the caller knows which configuration needs fixing.

## 4. Properly Understanding Target `if` and `unless` Conditions

Ant allows a target to run only when a property is set or unset:

~~~xml
<target name="production-only" if="is.production">
    <echo message="Production-specific task" />
</target>

<target name="non-production-only" unless="is.production">
    <echo message="Non-production task" />
</target>
~~~

A common point of confusion is that target `if` and `unless` check property existence, rather than evaluating string contents as `true`/`false` in the usual sense.

Example:

~~~xml
<property name="is.production" value="false" />

<target name="production-only" if="is.production">
    <echo message="This target still runs because the property exists" />
</target>
~~~

The `is.production` property has been set, even though its string value is `false`. Therefore, the `production-only` target still runs.

To check a specific value, create a conditional property using the `condition` task. If the value might be entered by an earlier target, place `condition` inside the validation target so it is evaluated after the user has entered the value:

~~~xml
<target name="validate-deploy-environment">
    <condition property="is.production">
        <equals arg1="${deploy.environment}" arg2="prod" />
    </condition>
</target>
~~~

The `is.production` property is only created when the comparison condition is true. Afterward, `if`/`unless` targets can rely on the existence of this property.

## 5. Designing Dual Interactive and Non-Interactive Flows

An easy-to-understand design separates the data-collection target from the validation target and the execution target.

~~~xml
<project name="deployment" default="deploy" basedir=".">

    <target name="prompt-deploy-environment">
        <input message="Choose environment (dev/staging/prod):"
               addproperty="deploy.environment"
               validargs="dev,staging,prod" />
    </target>

    <target name="validate-deploy-environment">
        <fail unless="deploy.environment"
              message="Missing deploy.environment" />

        <condition property="deploy.environment.valid">
            <or>
                <equals arg1="${deploy.environment}" arg2="dev" />
                <equals arg1="${deploy.environment}" arg2="staging" />
                <equals arg1="${deploy.environment}" arg2="prod" />
            </or>
        </condition>

        <fail unless="deploy.environment.valid"
              message="Unsupported deploy.environment: ${deploy.environment}" />
    </target>

    <target name="deploy" depends="validate-deploy-environment">
        <echo message="Deploying to ${deploy.environment}" />
        <!-- Deployment tasks -->
    </target>

</project>
~~~

Interactive run:

~~~text
ant prompt-deploy-environment deploy
~~~

Ant runs the `prompt-deploy-environment` target first, receives the value from the terminal, and then proceeds to the `deploy` target. Because both targets execute in the same Ant run, the entered property is used in the validation and deployment steps.

Non-interactive run:

~~~text
ant -noinput -Ddeploy.environment=staging deploy
~~~

The property is already provided before the build runs. The `deploy` target does not need to invoke the prompt; the `validate-deploy-environment` target checks the value before executing.

This structure has an important advantage: the `deploy` target always requires valid parameters, while whether parameters come from a terminal or a pipeline is decided at invocation time. If a default value is declared at the project level, the `input` task will see that the property already exists and skip the prompt; therefore, think carefully before adding defaults for deployment parameters.

## 6. Designing Non-Interactive Mode for CI

### 6.1. Using `-noinput` in Automated Runs

The command-line option:

~~~text
ant -noinput deploy
~~~

tells Ant not to wait for interactive input. This is the right option for CI, cron jobs, and automated scripts.

However, `-noinput` does not automatically generate values for missing properties. The build still needs to receive data via `-D`, property files, environment variables, or designed defaults. If an `input` task still needs an answer without a suitable data source, the build cannot fulfill that request and must stop.

Do not rely on CI automatically sending an Enter keystroke or default answers. That makes the build dependent on terminal behavior and risks choosing the wrong environment or configuration.

### 6.2. Supplying Properties Before Invoking Ant

Example using a property file:

~~~text
ant -noinput -propertyfile config/ci.properties deploy
~~~

Or passing non-sensitive parameters directly:

~~~text
ant -noinput -Ddeploy.environment=staging -Dpackage.variant=full deploy
~~~

In a pipeline, values can come from job configuration, environment variables, or an earlier approval step. The build file should only verify that they are present and within the allowed domain of values.

### 6.3. Using an Input Handler Only When a Custom Input Mechanism Is Truly Needed

Ant supports the `-inputhandler` command-line option to specify a class that handles input requests. This mechanism is intended for cases where a project needs a custom input handler, such as reading data from a controlled source or integrating with a custom operations system.

For most pipelines, a simpler and more controllable approach is passing all properties before running Ant and enabling `-noinput`. Only implement a custom input handler when there is a clear requirement for how data is collected and validated.

## 7. Choosing Default Values Intentionally

Not every parameter needs to be mandatory. Some options can have reasonable defaults, such as `package.variant=standard` or `test.profile=unit`.

You can declare a default property:

~~~xml
<property name="package.variant" value="standard" />
~~~

Callers can still pass a different value:

~~~text
ant -Dpackage.variant=full package
~~~

Properties passed from the command line are user properties and exist before the build file declares defaults. Because Ant properties are not overwritten by subsequent standard declarations, the command-line value is preserved.

For high-impact parameters such as deployment environment, target account, or data deletion operations, do not choose dangerous defaults. Require callers to pass them explicitly and use `fail` if missing.

A practical guideline:

| Parameter Type | Suggested Handling |
|---|---|
| Low-risk build option | Can provide an explicit default |
| Application runtime environment | Use a default for local if appropriate; CI passes explicitly |
| Deployment environment | Require explicit input and validate against an allowed list |
| Critical input paths | Check existence and path type before running |
| Destructive operation confirmation | Require explicit confirmation in interactive mode; CI mode uses a separate approval condition |
| Passwords or tokens | Retrieve from a secret store/CI secret; never store in build files or logs |

## 8. Validating Paths and String Parameters

Not every parameter is a simple choice. A build may need to receive a source directory, artifact path, or release version.

Example checking an input directory:

~~~xml
<target name="validate-input-directory">
    <fail unless="input.dir"
          message="Missing required property: input.dir" />

    <available file="${input.dir}"
               type="dir"
               property="input.dir.exists" />

    <fail unless="input.dir.exists"
          message="input.dir must point to an existing directory" />
</target>
~~~

The `available` task checks the existence and type of the path, then creates the `input.dir.exists` property if the condition is true.

If the parameter is a file, use `type="file"`. If the path must stay within an allowed root directory, also check the normalized path and its relationship to that root directory. Merely checking that a file exists is not enough to prove the path belongs within the project's scope.

For version strings, validate against naming conventions accepted by the project. Do not concatenate unvalidated user input directly into paths or system commands; special characters can alter how the shell or task interprets arguments.

## 9. Handling Confirmation for Critical Operations

Some targets have significant impact, such as production deployment, deleting data, or overwriting artifacts. In interactive mode, you can require user confirmation:

~~~xml
<target name="confirm-production-deploy">
    <input message="Deploy to production? Enter yes or no:"
           addproperty="confirm.production"
           validargs="yes,no" />

    <fail unless="confirm.production"
          message="Production confirmation is required" />

    <condition property="production.confirmed">
        <equals arg1="${confirm.production}" arg2="yes" />
    </condition>

    <fail unless="production.confirmed"
          message="Production deployment was not confirmed" />
</target>
~~~

In CI, do not wait on this prompt. The pipeline should have an approval step or environment protection condition before invoking the deployment target. Once approved, the job passes an explicit confirmation property:

~~~text
ant -noinput -Dconfirm.production=yes -Ddeploy.environment=prod deploy-production
~~~

The deployment target must validate both confirmation and environment. The confirmation property is only build input data; it does not replace CI system approval permissions and access control.

In particular, never design missing confirmation to automatically default to `yes`. When information is missing, stop the build with a clear message.

## 10. Protecting Sensitive Information When Collecting Parameters

The standard `input` task should not be treated as a secure password input mechanism. Depending on the input handler and terminal, user-entered text may be echoed or logged. Similarly, values passed via `-D` may be exposed in command history, process lists, logs, or error reports.

For passwords, API keys, and access tokens:

- Retrieve values from a secret store or the CI's secret mechanism.
- Do not commit secrets into property files.
- Do not `echo` secret values in build files.
- Avoid passing secrets directly on the command line if the environment may record command lines.
- Do not enable verbose logging if it could expose values.
- Only pass secrets to tasks that actually need them and keep their usage scope as narrow as possible.
- If interactive entry is unavoidable, use a specialized input handler capable of handling sensitive data according to project policy.

You can log environment names or job IDs for traceability without printing tokens or passwords. For example, logging "Deploying to staging" is more useful than printing the entire authentication configuration.

## 11. Common Mistakes

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Build hangs waiting for input in CI | Target still calls `input` while the property has not been provided | Pass properties before running and use `-noinput` |
| `input` task does not display a prompt | The `addproperty` property already exists | Check where the property is set on the command line, property file, or project level |
| Entered value is rejected | `validargs` does not contain the value or letter case differs | Standardize the allowed value set and spelling |
| Build runs against the wrong environment | Default property or pipeline value is not as expected | Print the selected environment name and validate the value domain before deploying |
| `if="flag"` still runs when `flag=false` | Target checks property existence, not boolean strings | Create a conditional property using `condition` |
| Build does not stop when a property is missing | No validation target exists or the consumer target does not depend on the validation target | Add `fail` and `depends` before main work |
| Values from property file are not used | Property was already set earlier or config file path is wrong | Check loading order and property assignment sources |
| Interactive build works but CI fails | Pipeline has no terminal or lacks parameters | Design a dedicated CI flow, passing all properties explicitly |
| Secrets appear in logs | Build echoes parameters or enables logging with sensitive content | Remove secrets from logs and use a secret store |
| Production deployment target runs unexpectedly | Defaults or confirmation conditions are overly permissive | Require explicit properties, validate environment, and use CI approvals |

## 12. Sample Workflow for a Dual-Mode Build

A workflow can be organized into the following steps:

1. Load non-sensitive configuration.
2. Collect parameters using `input` when running in an interactive terminal.
3. Receive parameters from the command line or property files when running automatically.
4. Validate required properties and value domains.
5. Validate input paths and environment conditions.
6. Run `compile`, `test`, `package`, or `deploy` after validation succeeds.
7. Log necessary non-sensitive values for traceability.

Example commands:

~~~text
# Interactive mode
ant prompt-deploy-environment deploy

# CI mode with property file
ant -noinput -propertyfile config/ci.properties deploy

# CI mode passing parameters directly
ant -noinput -Ddeploy.environment=staging deploy
~~~

All three invocations lead to the `deploy` target with a validation step. The only difference is the source providing the properties.

## 13. Design Principles

- Use `input` for choices that require the runner's answer in a terminal.
- Use `validargs` when answers belong to a fixed set of values.
- Remember that if a property already exists, the `input` task does not prompt again.
- Use `-D`, property files, or environment variables for automated mode.
- Enable `-noinput` in CI to avoid depending on prompts.
- Validate parameters with `condition`, `available`, and `fail` before main operations.
- Remember that target `if`/`unless` check property existence, not interpret the string `false`.
- Do not use dangerous defaults for deployment environments or destructive operations.
- Do not store or print secrets in build files, command lines, or logs.
- Use CI approval mechanisms for production operations; a confirmation property is only an additional input.

A well-designed Ant build always knows which parameters it needs, where to obtain them, and must stop when data is invalid. By separating collection, validation, and execution steps, the build can run reliably both in an interactive terminal and in an automated environment without human input.
