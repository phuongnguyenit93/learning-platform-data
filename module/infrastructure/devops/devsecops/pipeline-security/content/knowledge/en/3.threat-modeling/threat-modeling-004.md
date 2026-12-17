# Risk of Command Injection via Metadata, Parameters, and Repository Content

CI/CD pipelines receive data from many sources: pull request titles, branch names, commit messages, manual run parameters, outputs from prior jobs, and files inside the repository. Data can pass through templates, environment variables, shell commands, build tools, or mechanisms for passing outputs between steps. If data controlled by a user or untrusted source is unsafely interpolated into a command, the pipeline may execute unintended commands.

This risk is especially severe when a job has permissions to read secrets, write artifacts, publish images, or deploy to production. A malicious character string in metadata can turn into a command on the runner; a change in a script or build configuration can cause arbitrary code to run during testing; an unsafe output can alter the behavior of a subsequent job. The trust boundary between contributors, the control plane, runners, and release systems is then broken.

This lesson focuses on identifying paths from input data to execution points, evaluating the privileges held by a job, and designing controls so that untrusted data cannot become commands or expand pipeline privileges. This is part of protecting the entire CI/CD pipeline from source code and workflow definitions through runners, dependencies, secrets, and release artifacts.

## Learning objectives

After this lesson, learners can:

- Identify metadata, parameters, outputs, and repository contents that can be controlled by an adversary.
- Distinguish shell command injection, argument injection, code execution from repository contents, and spoofing of data passed between jobs.
- Trace paths from data sources across trust boundaries to sinks capable of execution or exercising privileges.
- Author workflows that handle inputs using environment variables, argument-passing APIs, allowlists, and appropriate type checks.
- Limit impact when untrusted code runs in a runner, while preserving evidence for auditing and investigation.

## 1. Scope of the threat

### What data must be treated as untrusted?

Data is considered untrusted when a lower-privileged actor or external system can influence its value without passing through controls commensurate with the privilege level of the job consuming the data. The data source does not need to come directly from a web form. Content inside the repository can also be untrusted input if a pull request originates from an external contributor, a bot, or an unreviewed branch.

| Input group | Examples | How data can be controlled |
|---|---|---|
| Event metadata | Pull request titles and bodies, issue comments, branch names, tags, commit messages, sender names, labels | Contributors or event-generating automations can set arbitrary values within platform limits |
| Run parameters | Manual workflow inputs, environment selections, release versions, image names, paths, or test filters | Initiators, API clients, or calling processes pass values |
| Variables and outputs | Environment variables, step/job outputs, matrix values, webhook values, or prior job values | A step processing untrusted data can write values consumed by a later step |
| Repository content | Scripts, Makefiles, package manifests, build files, Dockerfiles, action metadata, test configs, submodules | Pull requests or dependencies can alter contents loaded and executed by the runner |
| Derived data | File names, paths, logs, artifact names, scanner tool outputs, test reports | External tools or source code content can generate data with special characters, multiple lines, or unexpected structures |

Do not infer that a value is safe merely because it is provided by the CI platform as a metadata field. The platform may authenticate who sent the event, but it does not guarantee that titles, comments, branch names, or parameters are safe to interpolate into a shell.

### Distinguishing related attack types

- **Command injection:** data alters the syntax of the executed shell or command, causing the shell to run additional unintended commands.
- **Argument injection:** data does not introduce new shell syntax but is interpreted by the target tool as a dangerous option or flag. For example, a filename starting with a hyphen may be interpreted as a program flag if argument separation is missing.
- **Code execution from repository:** the runner executes scripts, hooks, plugins, or build tasks supplied by the repository or dependencies. This is a code execution path even when no command string is injected into a shell.
- **Output or workflow command spoofing:** output data is misinterpreted as a control directive, environment variable, or new output, altering subsequent steps.

These types can combine. For instance, an artifact name built from metadata can enter a shell command, its output can be written to a control file, and a deployment job can use that value to select a target resource.

## 2. Threat model: from data source to execution point

When analyzing a workflow, identify at least four components:

1. **Source:** where data first appears, such as a pull request, manual input, API, or contributor-modified file.
2. **Transformation:** templating, string concatenation, decoding, normalization, path joining, JSON generation, output writing, or passing through environment variables.
3. **Sink:** shell, argument-receiving program, interpreter, build command, workflow command mechanism, deployment API, or privileged path resolver.
4. **Privilege and impact:** tokens, secrets, registry write rights, cloud permissions, runner access, and environments the job can affect.

```mermaid
flowchart LR
    S[Metadata / input / repository] --> T[Template, env var, output]
    T --> Q{Data and boundary controls?}
    Q -->|Missing controls| X[Shell / tool / workflow command]
    Q -->|Appropriate controls| V[Context-validated value]
    V --> X
    X --> R[Runner and job permissions]
    R --> I[Secrets, registry, cloud, artifacts, environments]
```

The diagram emphasizes that checking data at one step does not automatically protect all downstream sinks. A string validated as an environment name can still be unsafe if interpolated into a shell. A value quoted to avoid shell injection can still be interpreted by the target tool as a dangerous option. Mitigations must match the final usage context.

### Points that commonly become sinks

- `run` fields or shell commands in workflows and composite actions.
- `eval`, string-based shell invocations, script-generating templates, or interpreters taking dynamic source code.
- Build, test, deploy tools, package managers, script hooks, and plugins invoked inside the runner.
- Writing data to control files such as the CI platform's environment/output files.
- File paths, archive names, image names, download URLs, or environment selectors passed into high-privilege tools.
- Artifact writing or deployment steps where data can determine release content or destination.

Do not search only for `bash` or `sh` commands. PowerShell, Python, Node.js, Make, build tools, and custom utilities can all become execution sinks if they interpret data as code or control arguments.

## 3. Common attack paths

### Direct interpolation of metadata into shell commands

In GitHub Actions, `${{ ... }}` expressions are substituted before the shell runs. If a contributor-controlled field is inserted directly into a `run` block, special characters in the value can become shell syntax.

Unsafe example:

```yaml
- name: Print pull request title
  run: |
    printf '%s\n' "${{ github.event.pull_request.title }}"
```

If the title contains shell syntax such as command substitution, the text injected into the script can be interpreted by the shell. Wrapping the expression in double quotes in YAML does not solve the problem, because the shell sees the text after the platform has substituted the expression.

A safer way to handle this is to pass the value through an environment variable, then use the variable as data:

```yaml
- name: Print pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
```

In this example, the runner passes the value into the process environment. The shell does not re-parse the contents of the variable value as command syntax during normal variable expansion. You must still preserve double quotes, use a fixed `printf` format, and avoid passing the variable into `eval`, `sh -c`, `bash -c`, or a dynamic code-generating command. Quoting rules must be written properly for the shell in use; the example above assumes a Bash-style shell.

### Turning data into program arguments

Even without shell injection, a value can be interpreted as a program option. For example, a tool accepting a filename or branch name as an argument may interpret a string starting with `-` as a flag. For tools supporting the `--` separator, use it to end the option list before passing user-controlled values:

```bash
tool -- "$UNTRUSTED_PATH"
```

Not every program supports `--`; check the interface of the specific tool. In Python or Node.js code, prefer APIs taking a separate argument list instead of concatenating a command string for a shell:

```python
import subprocess

subprocess.run(["scanner", "--format", "json", "--", user_supplied_path], check=True)
```

```javascript
import { execFile } from "node:child_process";

execFile("scanner", ["--format", "json", "--", userSuppliedPath], (error, stdout) => {
  if (error) throw error;
  process.stdout.write(stdout);
});
```

Argument-array APIs prevent the shell from parsing a command string, but do not automatically ensure arguments are valid for the program's logic. Allowlists, length limits, path checks, and clear boundaries on what the program is permitted to do are still required.

### Using eval or dynamic command generation

Patterns like `eval "$VALUE"`, `sh -c "$COMMAND"`, `bash -c "$INPUT"`, `exec($value)`, or constructing a script snippet from data turn data into code. Avoid these patterns in pipelines. When selecting an action is needed, map a validated value to a fixed command:

```bash
case "$TARGET_ENV" in
  staging) deploy-staging ;;
  production) deploy-production ;;
  *) printf '%s\n' "Invalid environment" >&2; exit 1 ;;
esac
```

The list of allowed values must be defined in protected code or policy. Do not let input supply command names, executable paths, or arbitrary argument fragments.

### Writing metadata to outputs or control files

Many CI platforms allow a step to write environment variables or outputs for subsequent steps to consume. On GitHub Actions, files such as `GITHUB_ENV` and `GITHUB_OUTPUT` are runner control interfaces. Directly writing multiline data or data containing delimiters without safe formatting can cause contents to be interpreted as unintended additional control entries.

An example risk is writing a pull request title directly to an output file in `key=value` format without verifying the value is single-line. An attacker can try inserting a newline and a new line to inject another output. Defenses include:

- Defining a fixed output schema, fixed key names, and expected data types.
- For single-line values, rejecting newlines or encoding the value into a single-line format such as compact JSON or base64 before writing.
- For multiline data, using platform-documented delimiter mechanisms, generating a sufficiently strong random delimiter, and verifying the delimiter does not appear in the data.
- Never using unvalidated output contents to construct commands, secret names, environment names, or access permissions in later jobs.

Output from a prior job remains data requiring validation. Passing through the official output mechanism only guarantees the transport mechanism, not that the content originates from a trusted source.

### Executing repository and dependency contents

A pipeline might never interpolate metadata into a shell yet still run pull-request-controlled code. Examples include `npm` lifecycle scripts, Makefiles, Gradle tasks, Maven plugins, test scripts, Dockerfiles, composite actions, or scripts referenced inside the repository. When a runner checks out an untrusted revision and executes these components, they can run commands with all privileges granted to the job.

Therefore, "repository content" is a critical input source in the threat model. Distinguish jobs checking contributed code from release jobs. Jobs checking untrusted code should run on isolated runners, with minimal tokens, no production secrets, and no write permissions to release registries. Only revisions that have passed review and security gates may enter high-privilege release flows.

### Combining privileged events with untrusted code

A dangerous configuration is a workflow triggered in a privileged context that subsequently checks out and runs code from an untrusted pull request. In GitHub Actions, examine uses of `pull_request_target` closely: this event runs the workflow in the context of the target repository and can carry broader permissions or secrets than the `pull_request` flow. If that workflow checks out the pull request's code and runs scripts or actions from it, untrusted code can execute in a privileged environment.

Keep workflows handling metadata or managing labels in a privileged context separate from steps executing contributed code. Do not check out and execute the head of an untrusted pull request in a job holding write tokens, secrets, or deployment permissions. If code testing is required, move that work into a low-privilege flow and a separate runner.

## 4. Risk analysis by trust boundary

| Boundary | Threat scenario | Potential impact | Priority controls |
|---|---|---|---|
| Contributor → CI event | Titles, comments, refs, or parameters contain malicious data | Command injection, flow manipulation, or anomalous inputs | Treat metadata as untrusted data; pass via variables/APIs; validate schema and allowlists |
| Event → workflow | Expressions directly interpolated into `run` or dynamic configs | Shell executes syntax controlled by the event sender | Do not interpolate directly into scripts; use env vars or structured data; avoid eval |
| Workflow → runner | Job checks out and runs scripts from an unreviewed revision | Arbitrary code execution on the runner | Separate workflows and runners by trust tier; minimal tokens; withhold sensitive secrets |
| Step → next output/job | Multiline data or spoofed outputs | Altering variables, outputs, or decisions of subsequent jobs | Fixed schemas, safe encoding, controlled delimiters, and re-validation at point of use |
| Runner → secrets and cloud | Malicious code executes in a high-privilege job | Secret leakage, cloud compromise, registry tampering, or unauthorized deployment | Dedicated workload identities, short-lived tokens, least privilege, separate build/deploy |
| Artifact → release | Artifact names or metadata used instead of content identifiers | Releasing the wrong artifact or substituting an artifact after checks | Use immutable digests, provenance, signatures, and digest-bound approvals |

### Considering security impact

A single command injection path can affect multiple security properties simultaneously:

- **Confidentiality:** malicious code reads environment variables, secrets, tokens, or workspace data and exfiltrates them.
- **Integrity:** malicious code alters source code, test results, artifacts, manifests, or deployment configurations.
- **Availability:** commands destroy workspaces, exhaust runner resources, delete artifacts, or disrupt the release process.
- **Identity and auditing:** a job uses a highly privileged machine identity while logs only show the triggering user, making it difficult to determine the executing principal and actual actions.

Severity depends on job permissions, secret sensitivity, network reachability, runner isolation, and the scope of resources the token can modify. The same command injection flaw in a read-only lint job may have far lower impact than a flaw in a production deploy job.

## 5. Defenses across the pipeline lifecycle

### At the source: identifying and constraining inputs

- List all metadata fields and parameters used by workflows. Document who can set each value and which events bring that value into the pipeline.
- Define data types, maximum lengths, character sets, and valid value domains. For environments, regions, actions, or resource names, use fixed allowlists.
- Do not use display names, commit emails, or user-supplied metadata as authorization criteria.
- For sensitive parameters, retrieve values from protected configurations or authenticated identities rather than trusting initiator-chosen inputs.

### During data transfer and transformation

- Avoid directly interpolating expressions or metadata into shell scripts. Pass data via environment variables or structured data files.
- Always quote variables appropriately for the shell, use fixed format strings, and do not re-enable shell parsing via `eval`, `sh -c`, or `bash -c`.
- Prefer APIs that accept argument arrays. Use the option terminator `--` when supported by the tool and when arguments could begin with a hyphen.
- Distinguish syntactic validation from semantic validation. A string may be character-valid yet still point to an unauthorized environment or resource.
- Normalize paths and verify they fall within allowed directories before reading, writing, or extracting. Account for symlinks and relative paths when controlling user-supplied paths.
- Re-validate outputs at job boundaries. Do not assume a prior job's output is trustworthy merely because it is stored in a platform output variable.

### At the workflow and control plane

- Keep token permissions minimal and enable only needed permissions in the jobs that require them. Never grant repository write or deployment permissions to jobs processing untrusted pull requests.
- Examine every trigger, especially triggers capable of running in a privileged context. Guard job execution conditions with review status, protected branches, and environment approvals.
- Never execute the head code of an untrusted pull request inside a workflow with secrets or privileged tokens.
- Pin actions, reusable workflows, and critical dependencies to immutable versions or digests; review changes in workflows and build scripts like executable code changes.
- Use explicit schemas for inputs and outputs. UI `choice` types or interface validations help reduce input errors, but do not replace enforcement-side validation.

### At the runner and target systems

- Use ephemeral runners or clean workspaces after every job; separate runners processing untrusted code from runners holding release privileges.
- Restrict access to networks, filesystems, the Docker socket, metadata services, and credentials available on runner hosts.
- Use workload identities and short-lived tokens, scoping issuer, audience, repository, ref, workflow, and environment appropriately.
- Only deploy jobs should hold deployment privileges; build jobs must not hold credentials capable of modifying production.
- Protect logs, artifacts, and provenance from modification by the very job being inspected. Record executing principals from the identity provider and target systems.

### Detection and verification

- Audit workflows for `${{ ... }}` expressions inside `run` blocks, command string concatenation, `eval`, `sh -c`, dynamic scripts, and output writes from unvalidated data.
- Use workflow analysis tools, secret scanning, and configuration checks to detect overly broad permissions or flows running untrusted code in privileged jobs.
- Create adversarial tests with strings containing quotes, newlines, delimiters, shell characters, and hyphen-prefixed names. Verify that data is treated as data and does not generate new commands or outputs.
- Verify that pull request check jobs cannot read secrets, obtain deployment tokens, or write release artifacts.
- Monitor token issuances, secret accesses, registry writes, and deployments to detect actions inconsistent with the identity or pipeline stage.

## 6. Practical example: handling a pull request title safely

Suppose a workflow wants to include the pull request title in a test report. Contributors can set any title. An initial workflow directly interpolates the title into `run`, creating a shell injection risk. The fix must address data passing, job permissions, and outputs.

Revised workflow example:

```yaml
name: Validate pull request

on:
  pull_request:

permissions:
  contents: read

jobs:
  report:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Record title as data
        env:
          PR_TITLE: ${{ github.event.pull_request.title }}
        run: |
          printf '%s\n' "$PR_TITLE" > pr-title.txt
          python - <<'PY'
          import json
          import os

          title = os.environ["PR_TITLE"]
          with open("pr-report.json", "w", encoding="utf-8") as report:
              json.dump({"title": title}, report, ensure_ascii=False)
          PY
```

Key points to note:

1. The expression fetching the title is placed in `env`; the value enters the process as data rather than being injected into shell syntax.
2. The shell uses a quoted variable and `printf` with a fixed format. The Python script reads the environment variable and writes JSON via a library, constructing no shell commands from the title.
3. The job only holds read permissions to repository contents. This workflow needs no production secrets, registry write rights, or deploy permissions.
4. If the report is passed to another job, the receiving job must validate the JSON schema and never use the `title` field as a command, environment name, or arbitrary path.

This example illustrates passing a single data field. In real workflows, also examine checked-out code, invoked actions, default repository permissions, and runners. If code checkout is unnecessary to generate the report, do not add a checkout step. If testing pull request code is required, do so in a separate job with minimal permissions and an isolated runner.

## 7. Threat modeling process for a workflow

You can follow these steps during a design review or when investigating a pipeline:

1. **Scope assets.** List secrets, tokens, artifacts, registries, cloud accounts, deployment environments, and workspace data the workflow can access.
2. **List triggers and principals.** Identify which events trigger the workflow, who can create events, who can manually dispatch, and which repository or environment permissions the workflow uses.
3. **Mark untrusted sources.** Record metadata, parameters, outputs, repository contents, dependencies, and data from external systems.
4. **Trace data paths.** Follow each value from source through templates, variables, files, outputs, and intermediate steps to shells, tools, APIs, or path resolvers.
5. **Identify sinks and privileges.** For each sink, record the runner, shell, tool, tokens, secrets, network access, and target resources commands can affect.
6. **Develop abuse cases.** Describe how a contributor could introduce malicious data into the workflow, turn data into commands or control arguments, and achieve what impact.
7. **Select controls and evidence.** Specify data-passing methods, allowlists, least privilege, runner isolation, security gates, logs, and adversarial tests.
8. **Assess residual risk.** Document assumptions, platform limitations, remediation owners, and conditions requiring release stops.

Example tracking table during a threat modeling session:

| Field | Sample content |
|---|---|
| Asset | Token with package registry write permissions |
| Source | Title of a pull request from a fork |
| Path | Event metadata → workflow expression → `run` shell |
| Sink | Shell on runner holding registry write token |
| Abuse case | Title contains shell syntax, causing runner to execute additional commands |
| Impact | Reading the token or altering packages if token is available in the job |
| Controls | Pass via env, proper shell quoting, remove write permissions, no secrets for PR jobs |
| Evidence | Workflow review, adversarial string tests, token permission logs, and verification of no registry write access |

## 8. Pre-production workflow checklist

- [ ] Enumerated metadata, parameters, outputs, files, and dependencies controllable by contributors or external systems.
- [ ] No direct interpolation of untrusted data into shell scripts or dynamic source code.
- [ ] No use of `eval`, `sh -c`, `bash -c`, or string-execution APIs with external data.
- [ ] Shell variables are quoted appropriately for the shell; programs receive arguments via array APIs where possible.
- [ ] Inputs use schemas, length limits, and semantically appropriate allowlists; environment selection is not dictated by arbitrary data.
- [ ] Outputs and control files have explicit formats; multiline data is handled safely and re-validated at point of use.
- [ ] Workflows do not run untrusted pull request code in jobs holding secrets or high privileges.
- [ ] Code validation jobs have minimal tokens, isolated runners, and no permissions to write release artifacts or deploy.
- [ ] Privileged jobs use dedicated workload identities, short-lived tokens, and resource-scoped permissions.
- [ ] Tested with data containing quotes, newlines, shell characters, delimiters, and hyphen-prefixed arguments.
- [ ] Logs and provenance enable tracing trigger, commit, workflow revision, executing principal, and generated artifacts.

Command injection risks in CI/CD commonly arise when data traverses multiple processing layers and is ultimately interpreted as code or directives. An effective threat model must connect data sources, transformation steps, sinks, and job privileges. When pipelines pass data contextually safely, separate untrusted code flows from release flows, and restrict runner privileges, malicious input is far less likely to turn into privileged actions or tamper with release artifacts.
