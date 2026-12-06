# Recording Necessary Logs While Avoiding Printing Secret Data

When a job in GitLab CI/CD runs, logs are the first source of information helping the team see what happened. Good logs show when the job started, which step is currently executing, what the outcome was, and where to investigate when an error occurs. However, logs can also become a leak point for passwords, tokens, access keys, or user data if scripts print too much information.

In GitLab, output written by a job to standard output (stdout) and standard error (stderr) is collected by the Runner into the job log, also known as the job trace. Anyone with permission to access the job can read the log in the GitLab UI or download it for analysis. Therefore, every `echo`, `printf`, error message, and debug mode in scripts must be treated as data that can be stored and shared according to project permissions.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with .gitlab-ci.yml. Learners will learn how to log enough information to diagnose pipelines, protect sensitive data in scripts, understand the limitations of masking, and safely handle debug modes when troubleshooting is required.

## Learning Objectives

After this lesson, learners will be able to:

- Explain how a job log is generated from script and Runner output.
- Choose what information to log to track progress and investigate failures.
- Identify commands and debug modes that can accidentally expose secrets.
- Manage sensitive variables using CI/CD variables with appropriate scopes and permissions.
- Explain what masking accomplishes and why masking cannot be treated as the sole security measure.
- Write scripts with helpful error messages without printing secret values.

## How Is a Job Log Generated?

When GitLab creates a job, GitLab Runner picks up the work and executes the commands declared in `script`, along with related sections such as `before_script` and `after_script`. Output written by commands to stdout or stderr is collected and displayed in the job's log.

For example, the following commands log a standard message:

~~~yaml
check:
  stage: test
  script:
    - echo "Starting unit tests"
    - ./scripts/test.sh
    - echo "Unit tests completed"
~~~

The printed lines and results emitted by `test.sh` appear in the job log. If a command returns a non-zero exit code, the job is usually marked failed; logs help readers identify the last step executed and the error details provided by the tool.

Logs contain more than just text intentionally printed by developers. Some commands or tools print information on their own—such as package managers, build tools, deployment commands, test runners, or service clients. Shell tracing and Runner debug modes can also expose commands or variable values during execution.

Therefore, inspect both the script and how tools are invoked. A script with no `echo` of a secret can still leak a token if a tool is configured to print full HTTP headers, connection configurations, or command lines with expanded variables.

## What Should Be Logged to Keep Logs Useful?

The purpose of logs is to help answer operational questions: what is the job doing, which version is it processing, which step completed, what category of error occurred, and where to check next. A diagnostic-friendly log typically includes:

- **Progress milestones:** start and completion of major phases and a summary of results.
- **Execution context:** job name, stage, environment, commit, or version being processed.
- **Verification results:** counts of passed/failed checks, name of the failing step, and exit code.
- **Filtered error details:** error type, involved component, and a reference ID to look up logs in another system.
- **Duration:** time taken by a step when tracking performance or spotting abnormally slow steps.

For instance, `event=tests_failed exit_code=1 commit=8ab42f1` is far more useful than `Something went wrong`, because readers immediately see the event, exit code, and relevant commit. However, logs do not need to dump all environment variables, configuration file contents, or input data to provide context.

### Using Structured Messages

A consistent logging convention makes searching and aggregating results easier. You can use `key=value` pairs, JSON, or whatever format your team's observability system uses. Example:

~~~sh
printf 'event=job_started job=%s stage=%s commit=%s\n' \
  "$CI_JOB_NAME" "$CI_JOB_STAGE" "$CI_COMMIT_SHORT_SHA"
~~~

This message records the job name, stage, and short commit hash. These are operational identifiers, not secret values. When logging branch names, tags, or user-supplied data, consider normalizing newlines and control characters to avoid log forging or breaking log formatting.

### Distinguishing Log Levels

Teams can standardize levels such as:

| Log Level | When to Use | Example |
|---|---|---|
| ERROR | A step cannot continue or the job fails | Cannot connect to registry; mandatory tests failed |
| WARN | There is an issue worth noting, though the job can continue | Using a dependency version nearing end of support |
| INFO | Key progress and results | Build started; package created; deployment completed |
| DEBUG | Details for investigating a specific issue | Diagnostic output from a library or tool |

Use INFO as the normal level and enable DEBUG only when investigating an issue. Debug output is typically much larger and can contain internal paths, arguments, response bodies, or credentials. Before sharing debug logs, review and scrub sensitive data.

## What Data Must Never Be Logged?

Do not log data that could allow someone to access systems, identify users, or hijack a sensitive session. Data that typically requires protection includes:

- Passwords, personal access tokens, project/group access tokens, deploy tokens, and `CI_JOB_TOKEN`.
- Private keys, signing keys, certificates containing private keys, and connection strings with credentials.
- Session cookies, bearer tokens, API keys, authorization headers, and registry credentials.
- Contents of `.env` files, secret configuration files, environment variables holding credentials, or command output that may print those values.
- Personal data, customer data, request/response payloads, or business data unnecessary for troubleshooting.

The following examples risk leaking information:

~~~sh
echo "$DEPLOY_TOKEN"
printf 'Database URL: %s\n' "$DATABASE_URL"
env
printenv
set
curl -v "$API_URL"
~~~

`env`, `printenv`, and `set` can display numerous environment variables. `curl -v` can print headers or connection details. If a variable contains credentials or a token, printing its full value puts the secret directly into the job log.

Never use error messages containing verbatim secret content, such as `Authentication failed for token abc...`. Instead, log the error type and a reference identifier:

~~~sh
printf 'error=authentication_failed service=artifact_registry\n' >&2
~~~

When referencing a credential, use the variable name or secret name, never its value. To verify that a required variable is configured, check whether it is empty without printing its contents:

~~~sh
if [ -z "$DEPLOY_TOKEN" ]; then
  printf 'error=missing_required_variable name=DEPLOY_TOKEN\n' >&2
  exit 1
fi
~~~

This message shows that the variable was not supplied without revealing its value.

## Managing Secrets in GitLab CI/CD

Secrets should be stored and provided to jobs via an appropriate variable or secret management mechanism rather than hardcoded in `.gitlab-ci.yml`, scripts, template files, or committed to the repository.

### CI/CD Variables

GitLab supports declaring CI/CD variables at scopes such as project, group, or instance. When configuring, choose the smallest scope that meets the requirement. A group-level variable can be accessed by many projects, so do not place application-specific secrets at a broad scope unnecessarily.

For sensitive variables, consider these options depending on your GitLab version and variable type:

- **Masked:** GitLab attempts to mask the variable value when it appears in job logs under supported masking conditions.
- **Hidden:** in supported versions, the value is hidden in the UI after creation to restrict viewing it again from the settings page.
- **Protected:** the variable is exposed only to pipelines running on protected branches or protected tags per project configuration.
- **Environment scope:** restricts the variable to matching environments, such as supplying staging deployment credentials only to staging jobs.
- **File type:** provides the variable's content as a temporary file whose path is stored in the variable; useful for tools that read certificates or configs from files.

These options address different goals. Masking lowers the risk of accidentally displaying a value; hidden restricts UI viewing; protected and environment scope limit where the variable is exposed. Choose according to actual job permissions and context.

### Example: Declaring and Using a Secret Variable

Suppose a deployment job requires a token named `DEPLOY_TOKEN`. A project administrator creates the variable in CI/CD settings, enables appropriate protection options, and scopes it by environment if needed. The script simply uses the variable in the deployment process:

~~~yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - |
      set +x
      if [ -z "$DEPLOY_TOKEN" ]; then
        printf 'error=missing_required_variable name=DEPLOY_TOKEN\n' >&2
        exit 1
      fi

      printf 'event=deployment_started environment=%s commit=%s\n' \
        "$CI_ENVIRONMENT_NAME" "$CI_COMMIT_SHORT_SHA"

      if ./scripts/deploy.sh; then
        printf 'event=deployment_succeeded environment=%s\n' \
          "$CI_ENVIRONMENT_NAME"
      else
        result=$?
        printf 'event=deployment_failed exit_code=%s environment=%s\n' \
          "$result" "$CI_ENVIRONMENT_NAME" >&2
        exit "$result"
      fi
~~~

The script does not print `DEPLOY_TOKEN`. `deploy.sh` reads the token from the process environment as designed by the deployment tool. `set +x` disables shell tracing inside the script block to reduce the chance of commands being printed with expanded values. If a child tool has its own verbose mode, configure that independently.

The job still records start time, environment, commit, outcome, and exit code. When a deployment fails, the team can find the cause in the tool's or deployment system's logs using safe reference IDs without printing the token.

### File-Type Variables

Some tools require certificates, keys, or configuration files. With a File-type CI/CD variable, GitLab writes the variable content to a temporary file and provides the file path to the job. Scripts can pass that path to the tool without printing its contents:

~~~yaml
sign_package:
  stage: package
  script:
    - |
      set +x
      test -n "$SIGNING_KEY_FILE" || {
        printf 'error=missing_signing_key_file\n' >&2
        exit 1
      }
      ./scripts/sign.sh --key-file "$SIGNING_KEY_FILE" dist/package.tar
~~~

In this example, `SIGNING_KEY_FILE` is the file path provided by GitLab for the File-type variable. Do not run `cat "$SIGNING_KEY_FILE"` or put file contents into debug messages. Follow the tool's guidance on file permissions and temporary data cleanup.

## What Does Masking Help With, and Where Are Its Limits?

Masked variables are helpful when a secret value accidentally appears verbatim in logs. GitLab can replace the registered value with a mask token in the job trace if the value meets masking requirements and is detected in exact form.

However, masking is not a mechanism that prevents a job from accessing or exfiltrating a secret. The script still receives the variable to perform its work; malicious code or unsafe commands can send the value to another server, write a transformed or split version of the value, or place the secret into an artifact. Encoded, escaped, truncated, or transformed forms no longer match the masked value exactly.

Therefore:

- Never intentionally print a secret assuming GitLab will always mask it automatically.
- Do not use masking as a substitute for least privilege, protected variables, or environment scoping.
- Do not pass secrets as command-line arguments if the tool can read from environment variables, files, or standard input; arguments can appear in process listings or debug logs.
- Do not write secrets into artifacts, caches, test reports, build files, or error messages.
- Do not let pipelines execute untrusted code with access to secret variables. Be especially cautious with merge requests from forks or unprotected branches.

If you suspect a secret has appeared in a log, treat that value as compromised: revoke or rotate the credentials, inspect storage locations and access permissions for related logs, artifacts, or caches, and then fix the script to prevent recurrence. Deleting or masking a log line does not replace invalidating exposed credentials.

## Debug Modes That Easily Leak Secrets

### Shell Tracing

Shell tracing is commonly enabled via `set -x`. When enabled, the shell logs commands after variable expansion before executing them. If a command uses a token or password directly, the expanded value can appear in the log.

Unsafe example:

~~~sh
set -x
curl -H "Authorization: Bearer $DEPLOY_TOKEN" "$API_URL"
~~~

When running commands that use credentials, do not enable tracing in that scope. `set +x` disables tracing in the current shell:

~~~sh
set +x
curl --silent --show-error "$API_URL"
~~~

The example still needs secure authentication configured for the actual tool. The key point is preventing the shell trace from printing expanded commands containing secrets. If tracing is enabled from the environment or Runner configuration, identify and disable that source per operational policy.

### `CI_DEBUG_TRACE` and Runner Debugging

GitLab supports `CI_DEBUG_TRACE` to enable more detailed tracing for a job during investigations. Tracing can expose detailed commands and environment information, creating a risk of leaking sensitive data. Never leave this mode enabled permanently, especially on jobs with deployment permissions or access to secrets.

If debugging must be enabled:

1. Pinpoint the exact job and issue to investigate.
2. Check whether the job is granted secrets or sensitive data; remove unnecessary permissions if possible.
3. Restrict who can run the pipeline and read logs.
4. Enable debugging briefly, gather the needed information, and disable it immediately.
5. Review logs and artifacts before sharing or long-term retention.
6. If there is any sign that credentials were exposed, revoke or rotate them.

Tool-specific verbose/debug modes such as `curl -v`, HTTP header logging, package manager debug output, or service logs must also be audited. Disabling `CI_DEBUG_TRACE` does not automatically stop child tools from printing sensitive information.

## Artifacts, Caches, and Other Storage Channels

The job log is not the only place that can retain data. Artifacts can hold reports, build packages, configuration files, or logs generated during execution. Caches can persist files across multiple runs and may be shared according to the project's cache configuration.

Before storing files, ask yourself:

- Does the file contain tokens, keys, cookies, `.env` files, configs with credentials, or user data?
- Who has permission to download artifacts or use caches under the current configuration?
- Does the file truly need to be passed to a downstream job or retained for investigation?
- Can a sanitized report with sensitive data stripped be saved instead of the raw file?

Only declare necessary paths in `artifacts.paths`, set appropriate expiration times, and avoid putting directories containing secrets into caches. Do not use artifacts or caches as a secret store. If a job needs a sensitive configuration file, use a File-type variable or an appropriate secret manager and never copy that file into an output directory.

Example artifact configuration saving only a dedicated test report:

~~~yaml
test:
  stage: test
  script:
    - ./scripts/test.sh --report reports/junit.xml
  artifacts:
    when: always
    paths:
      - reports/junit.xml
    expire_in: 1 week
~~~

Before using this configuration, verify that the report contains no sensitive data. `when: always` saves the report even if the job fails, making it even more important to ensure the report contents are safe to store and share.

## Troubleshooting Workflow Without Leaking Data

When a job fails, investigate in the following sequence:

1. **Identify scope:** note the job name, stage, commit, environment, and failing step.
2. **Read messages safely:** look for exit codes, error categories, service names, or reference IDs; avoid copying verbatim lines that might contain credentials.
3. **Verify configuration sources:** confirm required variables exist and are scoped to the running branch, tag, or environment. Record only present/missing status, never print values.
4. **Inspect tools:** review application or CLI log settings, turn off header and secret printing, and enable narrow debugging only when needed.
5. **Compare with a passing run:** use commits, tool versions, and reference IDs to locate relevant changes.
6. **Handle exposed data:** if logs, artifacts, or caches contain secrets, revoke credentials first, then audit access permissions and storage.
7. **Improve the script:** replace generic messages with structured logs, add safe error codes, and remove commands that print sensitive variables or files.

Never ask others to paste tokens or passwords in merge requests or chats for debugging. If configuration needs verification, authorized personnel can inspect variable names and scopes in CI/CD settings without sharing values.

## Key Takeaways

- The Runner collects a job's stdout and stderr into the job log; both commands and child tools contribute to log output.
- Logs should record progress, context, results, and necessary error details, never tokens, passwords, private keys, cookies, or sensitive data.
- Use CI/CD variables with minimal scope; consider masked, hidden, protected, environment scope, and File type as needed.
- Masking only reduces visibility of matching verbatim values; it does not prevent scripts from reading or exfiltrating secrets.
- Avoid `env`, `printenv`, `set`, `echo` of secrets, shell tracing, and verbose modes that may print headers or credentials.
- Do not store secrets in artifacts or caches. Audit both reports and output files before saving them.
- When a secret is suspected to be exposed, revoke or rotate the credentials and inspect all copies that may have been saved.

## Self-Check Questions

1. Why should a job's stdout and stderr be treated as data that can be stored and shared?
2. Name three types of information useful for investigating a job without revealing secrets.
3. What risk do masked variables reduce, and what script behavior can they not prevent?
4. Why can `set -x`, `CI_DEBUG_TRACE`, or `curl -v` expose sensitive data?
5. If a token is found in a job log or artifact, what action must be taken before continuing the pipeline?
