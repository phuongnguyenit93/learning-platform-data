# Passing data via variables instead of concatenating directly into command strings

CI/CD pipelines frequently receive data from pull requests, branch names, tags, webhooks, manual run parameters, commit metadata, configuration files, and external systems. These values can influence build, test, packaging, or deployment commands. If data is concatenated directly into command strings, a value intended as text can be interpreted by a shell, interpreter, or downstream tool as executable syntax. Consequences can include running unintended commands, reading secrets, modifying workspaces, or altering release artifacts.

Within **DEVSECOPS_PIPELINE_SECURITY**, a core principle is maintaining the boundary between **data** and **executable commands**. Place inputs into variables or separately passed arguments, validate types and values, and then invoke programs using argument lists or structured APIs. Never construct a new command string by concatenating user- or externally-controlled values. This practice must be paired with least privilege, appropriate runners, and secret controls, since a process handling untrusted data can still cause harm if run with overly broad permissions.

## 1. Understanding the boundary between data and code

An input value can be:

- Branch name, tag, revision, filename, or path.
- Pull request title and body, commit message, username, or webhook metadata.
- Workflow parameters such as target environment, version, build mode, or test options.
- Package name, image, registry, URL, or service query parameters.
- Contents of files downloaded, generated, extracted, or fetched from other repositories.

These values must be treated as untrusted data until contextually validated. Coming from an internal repository or being submitted through the CI UI does not make an input safe by itself. Contributors can control pull request content; webhooks can receive payloads from external services; manual operators can enter special strings or select unexpected values.

**Command code** is content parsed by a shell or interpreter into operations. Examples include shell scripts, PowerShell, Python, JavaScript, template expressions, dynamic SQL, CLI commands, and config files capable of invoking plugins or hooks. When data is concatenated into code prior to interpreter parsing, characters within the data can alter command structure.

The flow requiring control typically takes this form:

1. The pipeline ingests a value from an external source or user.
2. The workflow forwards the value to an execution step.
3. A shell, script, or tool parses that value.
4. The value affects commands, paths, queries, resource names, or environment selection.
5. The process executes operations under the job's identity and privileges.

Identify points where data reaches a *sink* capable of executing or accessing resources. Ingestion controls must match how data is consumed at the sink; checking that a string is a valid environment name is insufficient if it is still concatenated into another dynamic shell snippet later.

## 2. Identifying command concatenation vulnerabilities

### 2.1. Direct interpolation into scripts

A dangerous pattern is placing external data expressions directly inside a workflow's command body:

```yaml
# Unsafe pattern: PR value is injected into shell string before shell parses it
steps:
  - name: Deploy
    run: deploy-cli --message "${{ github.event.pull_request.title }}"
```

If the pull request title contains quotes, delimiters, or shell syntax, the interpolated command string can be altered before the shell executes it. Quotes surrounding the expression do not guarantee safety, because platform interpolation occurs before the shell parses the script.

Another case is concatenating branch names or parameters into commands:

```sh
# Unsafe pattern
eval "build-tool --target $BUILD_TARGET"
```

`eval` instructs the shell to parse the string an additional time. Data meant only as a variable value can turn into new syntax. Similar patterns include `sh -c`, `bash -c`, `Invoke-Expression`, commands generated from unescaped templates, and scripts built by string concatenation.

### 2.2. Passing data via environment variables

On CI platforms supporting step-level environment variables, assign values to variables first, then read those variables inside scripts. Illustrative example using syntax common to some workflow platforms:

```yaml
steps:
  - name: Deploy
    env:
      TARGET_ENV: ${{ inputs.target_environment }}
    run: |
      case "$TARGET_ENV" in
        staging|production) ;;
        *) printf '%s\n' 'Invalid deployment environment' >&2; exit 1 ;;
      esac

      deploy-cli --environment "$TARGET_ENV" manifest.yaml
```

The value is passed as data within the step's environment. The shell does not re-parse characters such as semicolons or parentheses inside double-quoted variable expansions. However, values must still be checked against allowlists, because the tool receiving arguments may interpret values according to its own rules. `env` and expression syntax depend on the CI platform; use officially supported input/environment passing mechanisms.

Environment variables separate data from code, yet they are not automatic secret storage. Child processes can inherit variables; debug logs, environment dumps, or untrusted scripts can read them. Never place secrets into variables of jobs processing untrusted code, and never propagate broad variables across steps that do not need them.

## 3. Passing structured arguments instead of building command strings

When invoking a program from a script, prefer APIs that accept the executable name and a separate list of arguments. This prevents a shell from re-parsing an application-concatenated string.

### 3.1. Python

```python
import os
import subprocess

target = os.environ["TARGET_ENV"]
allowed_targets = {"staging", "production"}

if target not in allowed_targets:
    raise SystemExit("Invalid deployment environment")

subprocess.run(
    ["deploy-cli", "--environment", target, "manifest.yaml"],
    check=True,
    shell=False,
)
```

Passing a list to `subprocess.run` keeps every argument distinct, and `shell=False` avoids spawning an extra shell to parse strings. The target program may still apply its own argument rules, so validate values and use end-of-options markers like `--` when supported and when data could be mistaken for flags.

Never change this example to `subprocess.run("deploy-cli --environment " + target, shell=True)`. That reverts to constructing executable commands from data.

### 3.2. PowerShell

```powershell
$target = $env:TARGET_ENV
$allowedTargets = @("staging", "production")

if ($target -notin $allowedTargets) {
    throw "Invalid deployment environment"
}

$cliArgs = @("--environment", $target, "manifest.yaml")
& "deploy-cli" @cliArgs
```

The call operator `&` executes the specified program; the argument array passes each value separately. Avoid `Invoke-Expression` or building a PowerShell string and executing it. For paths or filenames, validate and constrain within allowed working directories.

### 3.3. JavaScript/Node.js

```javascript
const { spawnSync } = require("node:child_process");

const target = process.env.TARGET_ENV;
const allowedTargets = new Set(["staging", "production"]);

if (!allowedTargets.has(target)) {
  throw new Error("Invalid deployment environment");
}

const result = spawnSync(
  "deploy-cli",
  ["--environment", target, "manifest.yaml"],
  { shell: false, stdio: "inherit" }
);

if (result.status !== 0) {
  throw new Error("Deployment command failed");
}
```

Set `shell: false` and pass an argument array to prevent shell string parsing. Never use `exec` with command strings containing untrusted data. If running a shell script is necessary, invoke a fixed script and pass individual arguments via runtime mechanisms.

## 4. Validating inputs by usage context

Placing data in variables or arguments preserves command structure, yet does not replace validation. A value can be shell-safe and still trigger unintended behavior in the target tool. For instance, a string starting with `-` can be parsed by a CLI as an option; a path can point outside the workspace; a URL can target an unauthorized host.

Apply these principles:

- **Prefer allowlists:** for environments, regions, actions, or run modes with finite value sets, accept only predefined values.
- **Validate types and ranges:** numbers must fall within allowed bounds; booleans must be boolean; strings must have bounded lengths and clear formats.
- **Validate structure:** branch names, revisions, packages, images, and resource IDs must follow syntax supported by target systems.
- **Normalize before checking:** normalize Unicode, path separators, or URL representations where appropriate; never validate one form and use another.
- **Constrain paths:** resolve paths, verify containment within the workspace or permitted directory, and account for symlinks.
- **Constrain URLs/network:** allow only necessary schemes and hosts; inspect redirects and target addresses when jobs access internal networks.
- **Reject malformed inputs:** never silently fall back invalid values to production environments, default paths, or alternate commands.
- **Check at point of use:** re-validate in critical executing components, as inputs may arrive from other workflows or intermediate artifacts.

Python path validation example:

```python
from pathlib import Path

workspace = Path(".").resolve()
requested = Path(input_path)
resolved = (workspace / requested).resolve()

if resolved != workspace and workspace not in resolved.parents:
    raise SystemExit("Path is outside the workspace")
```

Checking after `resolve()` catches paths containing `..` and symlinks pointing outside the workspace. Decide beforehand whether the root directory itself or symlinks are allowed; the example above illustrates scope restriction, not a universal policy for every tool.

## 5. Avoiding dynamic execution mechanisms

Certain APIs intentionally parse data into code. They blur the data/code boundary and must be eliminated from untrusted input handling paths:

| Mechanism | Risk | Mitigation |
|---|---|---|
| `eval`, `exec`, or `Invoke-Expression` | Interprets data strings as expressions/commands. | Use data structures, fixed-name functions, or allowlist dispatch. |
| `sh -c`, `bash -c`, `cmd /c` with concatenated strings | Shell re-parses strings containing input. | Invoke fixed executables with separate arguments; if shell is required, keep the script fixed. |
| Templates containing user content | Content can be evaluated as template expressions or code. | Use fixed templates, passing data into context-escaped fields. |
| Generating YAML/JSON via string concatenation | Quotes, newlines, or special characters can alter structure. | Use standard serializers and schema validation. |
| Dynamic SQL or queries | Data can alter query syntax. | Use parameterized queries and parameterized query APIs. |
| Fetching scripts from URLs and running directly | External sources control code executed on runners. | Pin source/version, verify checksum/signature, review, and run in isolation. |

If a pipeline needs to select one operation among many, use a lookup table mapping validated values to fixed functions or commands. Never let inputs determine arbitrary code blocks.

## 6. Caution with option names, paths, and file contents

Even without shell injection, data can be misinterpreted by target tools:

- **Option injection:** a filename beginning with `-` can be treated by a CLI as a flag. When supported by the tool, use `--` to end options or pass paths via dedicated flags.
- **Path traversal:** `../` or symlinks can cause reads/writes outside the intended directory. Resolve paths and check containment post-normalization.
- **Wildcards/globbing:** shells can expand `*`, `?`, or patterns into multiple files. Quote variables and use file APIs instead of constructing patterns from data.
- **Newline/control characters:** values can corrupt config files, logs, or line-based protocols. Validate lengths, characters, and escape per target format.
- **Differing parsers:** YAML, JSON, TOML, XML, and templates have distinct escaping rules. Use serializers rather than manual string concatenation.
- **Archive extraction:** entry names inside archives can contain abnormal paths or symlinks. Validate extraction targets and do not execute files merely because they were just extracted.

Do not apply one generic escaping function across all contexts. HTML escaping does not protect shells; shell quoting does not protect SQL; JSON serialization does not validate paths. Choose defenses matching the exact parser or API receiving the data.

## 7. Handling inputs inside CI/CD workflows

Workflows must distinguish trusted from untrusted inputs by origin. Pull requests from forks, external webhooks, commit metadata, and manual inputs should be treated as untrusted until checked. Review these steps:

1. **Trigger:** who can create the event, send the payload, or launch the workflow?
2. **Expression:** which values are interpolated into YAML, shell, templates, or job names?
3. **Environment/argument:** is data passed via variables or separate argument lists?
4. **Validation:** are allowlists, length limits, types, and value ranges enforced?
5. **Execution:** which programs consume the data, under which identity and privileges?
6. **Output:** is data written to logs, summaries, artifacts, caches, or workflow commands?

For example, with pull request metadata, pass values into environment variables using platform-supported mechanisms, then use fixed scripts to process them. If displaying a PR title is needed, escape newlines and control characters before writing summaries; never concatenate the title into a shell command.

Workflow expressions also require care. An expression placed inside a `run` field may be interpolated prior to shell parsing; the same expression placed inside an `env` field or structured input may be passed by the platform as data. Details vary across platforms, so verify evaluation order and variable-passing mechanics in your CI platform's official documentation.

## 8. Do not let inputs control secrets or deployment privileges

Separating data and code is insufficient if jobs handling untrusted inputs can read secrets or access sensitive resources. A pull request can modify test scripts, which can then read all environment variables in the job. Therefore:

- Separate jobs checking contributed code from release jobs holding secrets.
- Do not grant production credentials, repository write tokens, or artifact signing permissions to fork jobs.
- Use ephemeral runners and dedicated workspaces for untrusted code; never share writable caches with privileged jobs without source controls.
- Restrict network, filesystem, container capabilities, and socket access of build/test processes.
- Issue short-lived workload-identity credentials for the exact job and environment.
- Place approvals and security gates before deployment or release artifact writing operations.
- Record trigger source, revision, job identity, output digest, and check results.

Environment variables are a data-passing mechanism, not an isolation boundary. Any code running within the same job may be able to read variables supplied to that job. Secrets should only be provided to trusted steps that genuinely need them.

## 9. Controlling data when logging and generating outputs

Untrusted inputs can also attack people or systems reading outputs. A PR title containing newlines can spoof multiple log lines; control characters can affect terminals; Markdown content can inject links or distort reports; special strings can be parsed as CI platform workflow commands.

When writing outputs:

- Do not print raw input data unnecessarily; prefer logging identifiers or standardized messages.
- Strip or escape control characters and newlines per log/summary format.
- Use logging libraries and serializers instead of concatenating JSON, YAML, or Markdown strings manually.
- Prevent input data from generating workflow control commands such as setting variables, annotations, or outputs if the platform uses special syntax.
- Never write secrets, tokens, auth headers, or personal data to logs.
- Bound output sizes to prevent log flooding and control report read access.

If displaying a value for diagnostics is necessary, clearly mark it as unvalidated data and encode characters capable of altering output structure. Always check your CI platform's command/annotation mechanics before logging user-controlled content.

## 10. Example of a safe input-processing flow

The diagram below illustrates how an environment parameter flows from trigger to deployment step. Data is passed as a value, checked against an allowlist, and then forwarded as an isolated argument to a fixed command. The job receives deployment permissions only after passing approval conditions.

```mermaid
flowchart TD
    A[Manual input / PR metadata] --> B[Workflow input binding]
    B --> C[Environment variable]
    C --> D[Type and allowlist validation]
    D --> E{Valid?}
    E -->|No| F[Reject and record safe error]
    E -->|Yes| G[Fixed script / argument array]
    G --> H[CLI with least privilege]
    I[Approval + security gate] --> H
    H --> J[Deployment result]
    J --> K[Audit event]
```

A secure flow preserves these properties:

- Workflows ingest data via typed inputs or supported environment fields.
- Scripts never interpolate data into source code or build dynamic command strings.
- Values are validated before reaching tools; failures stop execution with safe messages.
- Commands and executables are fixed; arguments are passed separately.
- Jobs hold only needed permissions and retain zero out-of-scope secrets.
- Results and metadata are logged in a safe, auditable format.

## 11. Input-to-command review process

When reviewing a workflow or script, follow these steps:

1. **Inventory sources:** triggers, manual inputs, webhook payloads, PR/commit metadata, environment variables, downloaded files, and artifacts.
2. **Locate sinks:** `run`, shell, PowerShell, `subprocess`, `exec`, templates, SQL, CLIs, build scripts, and deploy commands.
3. **Trace flows:** determine which source values reach which sink parameters or expressions.
4. **Inspect passing mechanisms:** is data placed in variables or isolated arguments, or concatenated into code strings?
5. **Check validation:** are allowlists, types, lengths, ranges, normalization, and path/URL limits appropriate?
6. **Check permissions:** can the process read secrets, write repositories/registries, access clouds, or deploy?
7. **Check outputs:** can values corrupt logs, summaries, artifacts, or workflow commands?
8. **Record evidence:** save workflow revisions, review results, boundary input tests, and verified controls.

Add tests with empty, oversized, wrong-type, quoted, delimited, newline, Unicode, `-`-prefixed, `..` path, and out-of-allowlist inputs. Tests must prove data stays data and invalid inputs are rejected; there is no need to run dangerous execution payloads in privileged environments.

## 12. Review checklist

- [ ] Identified all input sources from PRs, forks, webhooks, tags, APIs, and manual actions.
- [ ] Never interpolate untrusted data directly into shell or script bodies.
- [ ] Never use `eval`, `exec`, `Invoke-Expression`, or `sh -c` with input-concatenated strings.
- [ ] Pass data via environment variables or structured inputs using platform mechanisms.
- [ ] Invoke programs with fixed executables and separate argument lists where possible.
- [ ] Enforce allowlists, type checks, lengths, ranges, and appropriate normalization on inputs.
- [ ] Resolve paths and constrain them within the workspace; restrict URLs/hosts as needed.
- [ ] Account for option injection, wildcards, newlines, symlinks, and archive extraction.
- [ ] Generate templates and YAML/JSON files via serializers or safe APIs.
- [ ] Jobs handling untrusted inputs hold no unnecessary secrets or deployment rights.
- [ ] Logs, summaries, and workflow commands cannot interpret input data as control structures.
- [ ] Boundary input tests and review evidence exist for critical input-to-command paths.

## 13. Records to retain

For each critical input flow, retain:

1. **Source and owner:** trigger type, generating user/system, trust level, and submission permissions.
2. **Data path:** workflows, variables, files, or arguments traversed before reaching execution steps.
3. **Sink and interpreter:** shell, runtime, CLI, template, or API receiving the value.
4. **Controls:** passing mechanism, validation rules, allowlists, job permissions, runner isolation, and error handling.
5. **Evidence:** reviews, boundary input tests, sanitized logs, workflow revisions, and check outcomes.

Re-review whenever adding triggers, workflow parameters, scripts, actions/plugins, build tools, or deployment steps. Keeping data as data from ingestion to consumption prevents external inputs from altering command structure while clarifying permissions and responsibilities across every step of the CI/CD pipeline.
