# Value-Type and File-Type Variables

Jobs in GitLab CI/CD often require configuration data to know which environment to build for, which tool version to select, or which service to connect to. Some data is just a short string such as an environment name or log level; other data is multi-line content such as a kubeconfig, certificate, or private key that a tool needs to read from a file.

GitLab provides two commonly used CI/CD variable types: value-type variables (Variable) and file-type variables (File). For a value-type variable, the content is provided to the job directly as the value of an environment variable. For a file-type variable, GitLab writes the configured content to a temporary file and sets the environment variable's value to the path of that file. Understanding this difference helps choose the right way to pass data, reduce errors when invoking tools, and protect sensitive information.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, covering jobs, stages, runners, building, testing, packaging, and deployment. It focuses on choosing between value-type and file-type variables, how to declare and use them in jobs, allocation scope, temporary file lifecycle, and principles for protecting configuration data.

## Learning objectives

After this lesson, learners can:

- Distinguish the values a job receives from value-type variables versus file-type variables.
- Choose the appropriate variable type for configuration data and tool requirements.
- Declare standard variables in `.gitlab-ci.yml` and configure file-type variables in GitLab CI/CD settings.
- Use file paths provided by GitLab without printing sensitive contents.
- Explain variable scope, access permissions, and lifecycle within a job.
- Avoid placing secrets in repositories, logs, artifacts, or caches.

## How are CI/CD variables passed into a job?

A CI/CD variable is a name-value pair provided by GitLab to a pipeline or job. Scripts and tools invoked from the job can read them as process environment variables.

For example, a job might receive:

- `APP_ENV` to know whether the application is running tests or staging.
- `LOG_LEVEL` to adjust logging verbosity.
- `BUILD_VERSION` to attach a version to a build package.
- `DEPLOY_TOKEN` to authenticate with a deployment service.
- `KUBECONFIG_FILE` to point to a Kubernetes connection configuration file.

Not every variable should be defined in the same place. Non-sensitive variables with defaults appropriate for the repository can be declared in `.gitlab-ci.yml`. Confidential information such as tokens, passwords, private keys, or environment configuration contents should be managed in CI/CD settings or an organization-approved secret manager.

## Value-type variable (Variable)

A value-type variable provides content directly as the value of an environment variable. This is the default type when declaring variables using the `variables` keyword in `.gitlab-ci.yml`, and is also the `Variable` type when creating a variable in the GitLab settings UI.

For example:

~~~yaml
variables:
  APP_ENV: "test"
  LOG_LEVEL: "info"
  RETRY_COUNT: "2"

unit_test:
  stage: test
  script:
    - ./scripts/test.sh --environment "$APP_ENV" --retries "$RETRY_COUNT"
~~~

In the example, the job receives `APP_ENV`, `LOG_LEVEL`, and `RETRY_COUNT` as environment variables. The script passes the values of `APP_ENV` and `RETRY_COUNT` to the test program.

Value-type variables are suitable for:

- Short strings such as environment names, deployment regions, or operating modes.
- Numeric values represented as strings, such as retry counts or service ports.
- Feature flags, version names, or simple configuration parameters.
- Tokens or passwords when the tool reads the value directly from the environment and the variable is stored in a securely managed source.

Environment variable values are generally handled as strings. If a program expects a number, boolean, or list, the script or application must parse and validate the data type. Do not assume GitLab automatically converts the string `"false"` into a boolean `false` or `"2"` into an integer.

### Declaring at pipeline level and job level

You can declare shared variables at the top level, then override them with job-specific variables when needed:

~~~yaml
variables:
  APP_ENV: "staging"
  LOG_LEVEL: "info"

unit_test:
  stage: test
  variables:
    APP_ENV: "test"
  script:
    - ./scripts/test.sh

deploy_staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh
~~~

`unit_test` uses `APP_ENV=test` declared specifically on the job. Other jobs receive the global value `staging` unless overridden by another variable source. This pattern is useful when jobs share a structure but need different configurations.

GitLab can receive variables from many sources such as instance, group, project, pipeline, job, schedule, and other variable mechanisms. When the same name appears in multiple places, GitLab's precedence rules determine the effective value. Therefore, name variables clearly, avoid unnecessary duplicate declarations, and inspect allocation scope if a job receives an unexpected value.

### Declaring in `.gitlab-ci.yml`

The `variables` keyword in `.gitlab-ci.yml` declares environment variables for a pipeline or job. These variables are stored alongside source code, so never place secrets here:

~~~yaml
variables:
  APP_ENV: "test"
  PACKAGE_FORMAT: "tar.gz"

package:
  stage: package
  script:
    - ./scripts/package.sh "$APP_ENV" "$PACKAGE_FORMAT"
~~~

In YAML configuration, variables declared this way are value-type environment variables. If you need a file-type variable, create it in GitLab CI/CD settings or via the API with type File; do not invent a `type: file` field under `variables` in `.gitlab-ci.yml` expecting GitLab to create a file.

## File-type variable (File)

A file-type variable stores configuration content as a temporary file in the job environment. GitLab creates a file from the configured value and provides the file path through the environment variable. Thus, the environment variable does not directly contain the file content; it contains the path for scripts or tools to open the file.

For example, if a file-type variable is named `KUBECONFIG_FILE`, the value received by the job is a path to a temporary file. The `kubectl` tool can read the configuration by taking that path:

~~~sh
kubectl --kubeconfig "$KUBECONFIG_FILE" get namespaces
~~~

File-type variables are suitable for data that tools must read from a file, such as:

- A kubeconfig used to connect to a Kubernetes cluster.
- CA certificates or client certificates.
- Private keys used for package signing or SSH authentication.
- Multi-line configuration files in JSON, YAML, or INI format.
- Tool configuration files that must be passed as a path argument.

The main benefit is that scripts do not need to embed entire file contents on the command line. Tools can read directly from the path supplied by GitLab, making multi-line content easier to handle and avoiding character-escaping issues.

## Creating a file-type variable in GitLab

You can create a file-type variable in the project UI:

1. Open the project in GitLab.
2. Go to **Settings → CI/CD** and expand **Variables**.
3. Select **Add variable**.
4. Enter the variable name in the **Key** field, for example `KUBECONFIG_FILE`.
5. Select **File** in the **Type** field.
6. Paste the file content into the **Value** field. For a kubeconfig, preserve the YAML structure and line breaks.
7. Choose the appropriate protection options and environment scope, then save the variable.

Section names or option locations may vary depending on the GitLab version and user permissions. Variables can also be created at the group or instance level if multiple projects need to share them; choose the smallest scope that satisfies the need.

File-type variables can also be managed via the API using the variable types supported by GitLab. Whether created via the UI or API, ensure the content is submitted in the correct format and access permissions are restricted.

## Using file-type variables in a job

Suppose a team has created a file-type variable `KUBECONFIG_FILE` in CI/CD settings. The following job checks that the file exists and is non-empty, then passes the path to `kubectl`:

~~~yaml
inspect_cluster:
  stage: test
  script:
    - |
      set +x
      if [ -z "$KUBECONFIG_FILE" ] || [ ! -s "$KUBECONFIG_FILE" ]; then
        printf 'error=missing_kubeconfig_file\n' >&2
        exit 1
      fi
      kubectl --kubeconfig "$KUBECONFIG_FILE" get namespaces
~~~

In this example:

1. `KUBECONFIG_FILE` is an environment variable holding the temporary file path.
2. `[ ! -s "$KUBECONFIG_FILE" ]` checks whether the file does not exist or has zero size.
3. `kubectl --kubeconfig` receives the path and reads the configuration content from the file.
4. The script does not print the kubeconfig content to the job log.

The `set +x` command disables shell tracing in that script section to reduce the risk of commands with sensitive arguments being printed to logs. If the invoked tool has its own verbose mode, check and disable any logging of authentication information by the tool itself.

### Example with a private key

A package-signing tool might require a path to a private key. Create a file-type variable named `SIGNING_KEY_FILE`, store the key content in CI/CD settings, and then use that path:

~~~yaml
sign_package:
  stage: package
  script:
    - |
      set +x
      if [ -z "$SIGNING_KEY_FILE" ] || [ ! -s "$SIGNING_KEY_FILE" ]; then
        printf 'error=missing_signing_key_file\n' >&2
        exit 1
      fi
      chmod 600 "$SIGNING_KEY_FILE"
      ./scripts/sign-package.sh \
        --key-file "$SIGNING_KEY_FILE" \
        dist/application.tar
~~~

The job passes the file path to the signing program. `chmod 600` restricts read/write permissions on the file to the executing account on operating systems supporting Unix-style permissions; verify that the file permissions suit the actual executor and tool. Never use `cat` to output a private key to the log.

## Comparing value-type and file-type variables

| Criterion | Value-type variable (Variable) | File-type variable (File) |
|---|---|---|
| Value received by job | Content of the variable | Path to a temporary file containing the configured content |
| How programs use it | Read environment variable or accept as an argument | Open the file via its path |
| Suitable data | Strings, flags, environment names, retry counts, tokens read from env by tools | Kubeconfig, certificates, private keys, multi-line configurations |
| Declaration in YAML | Can be declared using `variables` | Created in CI/CD settings or API with type File |
| Handling line breaks | Can be complex when passing multi-line content through environment or shell | Content is stored in a file so preserving file structure is more convenient |
| Lifecycle | Variable exists in the job environment according to its granted scope | Temporary file is created for the job to use; the path is meaningful only in that job's environment |
| Common risks | Printing the value, putting it into commands or logs, placing secrets in YAML | Printing file contents, copying the file into artifacts/caches, or assuming the path exists in another job |

Neither variable type automatically guarantees confidentiality. You must evaluate storage sources, allocation permissions, protected refs, environment scopes, Runner permissions, and how scripts use the values.

## Scope and lifecycle of file-type variables

File-type variables are provided to a job by GitLab when the variable meets applicability criteria under scope and policy rules. GitLab creates the temporary file in the job's execution environment and the environment variable holds the path to that file.

Several consequences to keep in mind:

- The file path belongs to the current job's environment; do not save the path expecting another job to use it.
- If multiple jobs need the same confidential configuration, each job should be granted the appropriate variable within its scope. Do not pass secrets through artifacts just to share files between jobs.
- When the job finishes, the working environment and temporary files are cleaned up by the Runner according to the executor's mechanism. Do not treat cleanup as a guarantee of physical secure deletion across every storage type.
- If a Runner is long-lived or an executor configuration retains volumes, inspect cleanup procedures to prevent temporary data from persisting unexpectedly.
- Do not include sensitive file paths in artifacts, caches, or logs unnecessarily.

## Protecting variables and sensitive data

For variables containing tokens, passwords, certificates, or private keys, manage them in CI/CD settings or a secret manager per organizational policy. Common GitLab options have distinct goals:

- **Masked:** attempts to obscure the value when it appears verbatim in job logs and meets masking requirements.
- **Hidden:** in supported versions, restricts viewing the value again in the UI after creation.
- **Protected:** restricts the variable to pipelines on protected branches or protected tags as configured.
- **Environment scope:** provides the variable only to matching environments, e.g., staging credentials only for staging jobs.
- **File type:** writes content to a temporary file so tools can read it by path.

Masking does not stop a script from reading or exfiltrating a secret. If a script prints a transformed, split, or encoded value, or writes the contents into an artifact, masking may not detect it. Therefore, never intentionally print secrets and do not enable broad debugging on jobs with access to sensitive data.

Practical guidelines:

- Grant variables only to the projects, branches, tags, environments, and jobs that actually need them.
- Use protected variables for deployment credentials and protect the corresponding refs.
- Never store secrets in `.gitlab-ci.yml`, scripts, template files, or commits.
- Never run `env`, `printenv`, `set`, `cat "$SECRET_FILE"`, or similar commands in jobs with confidential data.
- Disable shell tracing (`set -x`) in sections using secrets and audit verbose modes of tools.
- Never include secret files in `artifacts.paths` or cache.
- Rotate credentials if you suspect a value has appeared in logs or output files.

## Choosing variable types in real-world scenarios

| Need | Variable type to consider | Usage |
|---|---|---|
| Select `staging` as the build environment | Value | `APP_ENV=staging`, read as an environment variable |
| Adjust logging level | Value | `LOG_LEVEL=info` |
| Configure retry count | Value | `RETRY_COUNT=3`, application converts to integer |
| Authenticate API with a token | Value or secret manager | Tool reads token from environment or supported secret mechanism |
| Connect to Kubernetes cluster with kubeconfig | File | `kubectl --kubeconfig "$KUBECONFIG_FILE"` |
| Sign packages with a private key | File | Pass file path to the signing tool |
| Multi-line TLS configuration | File | Tool reads certificate or key from path |
| Multi-line JSON/YAML configuration | File if the tool accepts a path | Pass path instead of printing or interpolating content into commands |

Start from the program's requirements: does it expect a string value or does it need to read a file? If it needs file contents, a file-type variable is usually simpler and less prone to escaping errors. If it needs a short string, a value-type variable is usually appropriate.

## Common errors and fixes

### Treating a file-type variable as directly containing the content

With a file-type variable, the environment variable's value is a path. Running `echo "$KUBECONFIG_FILE"` prints the path in the log, not the kubeconfig content. If a tool needs the content, pass the file through an interface the tool supports; do not assume the environment variable already contains the file content.

### Passing a file path to a tool expecting content

Some programs require content in an environment variable, whereas a file-type variable provides a path. Read the tool's documentation and use `--config-file`, `--key-file`, or stdin reading if available. If you must load the content into a variable, handle special characters carefully and avoid printing the variable to logs.

### Declaring type File in `.gitlab-ci.yml`

The `variables` keyword in `.gitlab-ci.yml` creates value-type variables. To use a file-type variable, configure type File in GitLab CI/CD settings or via the API. Do not add a custom YAML structure like `type: file` under a variable expecting GitLab to treat it as a file variable.

### File does not exist or is empty

Check whether the variable is provided to the pipeline according to protected status and environment scope. Verify the key name is exact, the job is running on an allowed ref, and the file has content. Log only a message indicating a missing variable or missing file—do not print secret values.

### Reusing the path in another job

The temporary file path belongs to the execution environment of the job that received the variable. If a subsequent job needs the same secret content, grant the file-type variable to the subsequent job under the appropriate scope. Do not transfer secret files via artifacts or caches without an explicit security design.

### Saving a secret file into an artifact or cache

Inspect `artifacts.paths`, `cache.paths`, copy commands, and build directories. Save only necessary outputs, exclude sensitive files, and set appropriate retention periods. If a secret is found to have been stored, revoke or rotate credentials and audit access to copies.

## Workflow for implementing variables in a pipeline

When adding a new variable, follow this sequence:

1. Determine whether the tool needs a direct value or a path to a file.
2. Classify the data: regular configuration or sensitive information.
3. Choose where to declare it: `.gitlab-ci.yml` for non-sensitive defaults; CI/CD settings or a secret manager for secrets and file variables.
4. Name variables clearly and consistently, avoiding name collisions across sources.
5. Restrict scope by project/group, protected ref, and environment.
6. In scripts, verify that the variable or file is provided without printing contents.
7. Pass the variable to the tool via the right interface: value argument, environment variable, file path, or stdin.
8. Inspect logs, artifacts, and caches to ensure no sensitive data is present.
9. Run the pipeline on representative refs and environments, then review access permissions and data lifecycle.

## Key takeaways

- Value-type variables provide content directly as an environment variable.
- File-type variables provide a path to a temporary file containing the configured content.
- `variables` in `.gitlab-ci.yml` declares value-type variables; type File is configured in GitLab CI/CD settings or API.
- Use value-type variables for strings, flags, and short parameters; use file-type variables when tools need to read content from a file.
- Temporary file paths belong to the job environment; other jobs need their own appropriate variable grants.
- Masking, hidden, protected, and environment scope serve different purposes; no single mechanism replaces access restrictions and avoiding printing secrets.
- Never store secret files in artifacts or caches; audit logs and rotate credentials if exposure is suspected.

## Self-check questions

1. For a file-type variable named `KUBECONFIG_FILE`, is the environment variable's value the kubeconfig content or the path to a file? Explain.
2. Why is `APP_ENV=staging` well suited to a value-type variable while a kubeconfig is usually suited to a file-type variable?
3. Can you declare a File-type variable directly using the `variables` keyword in `.gitlab-ci.yml`?
4. Why should a subsequent job not assume it can reuse the temporary file path from an earlier job?
5. If a job needs to read a private key while avoiding key exposure, how should you configure the variable and invoke the signing tool?
