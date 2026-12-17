# Quoting, argument separation, and the risk of treating data as command options

In `DEVSECOPS_PIPELINE_SECURITY`, input data from pull requests, webhooks, branches, tags, commit messages, or dispatch actions can pass through multiple parsing layers before reaching a program invoked on a runner. If data is concatenated into a command string, a shell may interpret part of the content as executable syntax. Even when properly quoted to keep data as a single argument, the target program may still interpret a value starting with `-` as a command option. These two problems must be distinguished and mitigated at their respective layers.

**Quoting** preserves value boundaries when a shell parses a command. **Argument separation** ensures each value is passed as a distinct argument. **Option injection** occurs when a program receives a data value but interprets it as a control flag. A secure pipeline must protect all three layers while validating data for its intended purpose.

## 1. Data passes through multiple parsing layers

An input value in a pipeline can be processed by multiple sequential parsers. For instance, a pull request title is placed in a YAML field, expanded by the CI platform's expression engine, handed to a shell, and finally parsed by a CLI. Each layer has its own quoting rules.

| Layer | Role | Risk if misunderstood |
|---|---|---|
| YAML/JSON or pipeline DSL | Parses workflow structure, strings, lists, and variables | YAML quoting only preserves the value inside config; it offers no protection when the value becomes a shell command. |
| CI template/expression | Substitutes context, inputs, or outputs before the job runs | Untrusted data injected directly into script bodies can alter script syntax. |
| Shell | Parses commands, quotes, variables, globs, redirects, substitutions, and operators | Unsafe string interpolation can spawn extra commands, redirects, or change argument counts. |
| Program argument parser | Interprets `argv` into options and positional arguments | A shell-safe value can still be treated as `--delete`, `-o`, or another flag. |
| Program logic | Processes paths, branch names, filenames, queries, or parameters | Data may exceed expected scope, point to wrong resources, or trigger out-of-contract behavior. |

No single pair of quotes protects all layers simultaneously. Determine precisely where data is substituted, which shell runs the script, and what rules the target program uses to parse arguments.

### YAML quoting is not shell quoting

YAML uses single quotes, double quotes, or block scalars to represent strings. Those quotes serve the YAML parser. After the orchestrator reads the config, the forwarded value may become an environment variable or script content. The shell applies its own rules at runtime.

Example configuration:

```yaml
steps:
  - name: Validate request
    run: |
      ./ci/validate.sh "${{ event.title }}"
```

In this example, if the platform substitutes `${{ event.title }}` directly into the `run` body before the shell parses it, the double quotes inside the script do not protect it. A title containing quote-closing characters and shell syntax can alter the parsed command. Wrapping the entire YAML value in double quotes does not solve this either, because the risk occurs later at the template and shell layers.

## 2. Distinguishing command injection and option injection

Two commonly confused vulnerability classes:

| Class | What happens | Conceptual example | Primary controls |
|---|---|---|---|
| Command injection | Data alters shell syntax or spawns unintended commands | Values with quotes, semicolons, or command substitution concatenated into scripts | Do not embed data in script code; pass via environment variables or separate arguments; avoid `eval` and intermediate shells. |
| Option injection | Value remains one argument yet the CLI interprets it as a flag | Filenames or branch names starting with `--config`, `-o`, or `--output=...` | Use `--` if supported by CLI, use clearly bounded option-value syntax, validate inputs, and prefer shell-free APIs. |

Proper quoting generally prevents the shell from splitting a string into multiple arguments or expanding wildcards, yet it does not alter the argument's content. If the value is `--help`, the program still receives the literal string `--help` and may treat it as a flag. Hence, quoting is necessary but insufficient.

For example, `tool "$INPUT"` passes exactly one argument. However, if `INPUT` begins with `--config`, the CLI may interpret it as an option. If `tool` supports the end-of-options marker, use `tool -- "$INPUT"` when the value is a positional argument. If the value belongs to a specific option, use the CLI's supported option-value syntax, such as `tool --label "$INPUT"`, and verify the parser does not treat that value as another option.

`--` works only if the target program supports the convention and it is placed in the right position. Never assume every executable, subcommand, or platform understands `--`. If a CLI lacks support, use appropriate APIs/libraries, named parameters, allowlists, or wrappers designed to accept data safely.

## 3. Passing data as data, not regenerating command code

The most important principle is keeping command code fixed and passing inputs through data channels. Never concatenate user-controlled strings into scripts and ask a shell to re-parse them.

### Avoid direct context interpolation in scripts

Common dangerous workflow pattern:

```yaml
steps:
  - name: Unsafe validation
    run: |
      ./ci/validate-title.sh "${{ event.pull_request.title }}"
```

The value is substituted into the script body before the shell runs. If it contains quote-closing syntax or shell operators, script logic can change. The fix is putting the value into the step's environment and reading the variable as data inside the script. The example below uses illustrative expression syntax; adapt context names to your platform.

```yaml
steps:
  - name: Validate title
    env:
      PR_TITLE: "${{ event.pull_request.title }}"
    run: |
      ./ci/validate-title.sh "$PR_TITLE"
```

Here, the value is not injected into shell command syntax. The shell expands the double-quoted variable into a single argument; contents inside the variable are not re-parsed as shell syntax. Even so, option injection at the CLI and business-rule validation for the title must still be addressed.

### Avoid `eval` and nested shells

`eval` tells the shell to parse a string again as command code. If the string contains input data, the data/code boundary is broken. Likewise, building a command string and passing it to `sh -c`, `bash -c`, or PowerShell `-Command` reintroduces injection risks.

Avoid doing this:

```bash
command_text="validator --title '$PR_TITLE'"
eval "$command_text"
```

Instead, invoke a fixed executable and pass arguments separately:

```bash
validator --title "$PR_TITLE"
```

If choosing among multiple operations is necessary, use conditionals and allowlists in code. Never construct arbitrary command names from inputs and execute them.

## 4. Quoting and argument separation in Bash/POSIX shell

In POSIX-style shells, double quotes around variables normally keep values as single arguments and prevent word splitting and pathname expansion. Single quotes preserve literal contents, though they cannot directly contain single quotes without proper representation. The key rule when passing variables is quoting in the right places.

| Syntax | Behavior | Assessment |
|---|---|---|
| `tool "$VALUE"` | Passes value as a single argument | Usually the right choice for a data parameter. |
| `tool $VALUE` | Shell may split words and expand wildcards | Unsafe for arbitrary data. |
| `tool "$@"` | Preserves each original argument when forwarding | Use to forward argument lists in scripts. |
| `tool "$*"` | Joins arguments into one string inside quotes | Destroys original argument boundaries. |
| `eval "tool $VALUE"` | Re-parses content as shell code | Avoid with input data. |

### Use `--` to end options when supported by the CLI

For positional arguments such as filenames, `--` usually signals to the CLI that subsequent arguments are not options. Example with `grep`:

```bash
pattern="$1"
file_path="$2"

grep -F -- "$pattern" "$file_path"
```

Here `--` stops `grep` from treating a pattern starting with `-` as a flag. Values remain quoted so each stays a single argument. Confirm that the specific CLI supports `--` and its placement matches the program's syntax.

For programs taking named options, pass values per the program's contract:

```bash
label="$1"
input_file="$2"

validator --label "$label" --input "$input_file"
```

If the parser supports `--name=value` syntax, `--label="$label"` can keep the value attached to the option name in a single token. Still, this depends on the parser and does not replace value validation. Read CLI docs, test with hyphen-prefixed inputs, and verify the program receives the intended value.

### Use arrays to preserve argument boundaries

When dynamically building parameter lists in Bash, use arrays instead of string concatenation:

```bash
args=(--format json --strict)

if [[ "$MODE" == "report" ]]; then
  args+=(--report)
fi

args+=(-- "$INPUT_PATH")
validator "${args[@]}"
```

`"${args[@]}"` expands each element into a separate argument. Strings with spaces or wildcard characters remain intact within their element. Using `${args[*]}` or unquoted array expansion breaks boundaries. Note that `--` in the example applies only if `validator` supports end-of-options markers.

### Forwarding arguments in scripts

If a wrapper script receives arguments from a caller and forwards them, use `"$@"`:

```bash
#!/usr/bin/env bash
set -euo pipefail

exec trusted-tool "$@"
```

Never use `eval`, `"$*"`, or unquoted `$@` to forward. If the wrapper adds fixed options, keep them separate and determine `--` placement per the program's syntax.

## 5. Option injection and hyphen-prefixed names

A file named `--output=/tmp/result` is still a valid filename on many systems. Calling `tool "$FILE"` without an option separator can cause the program to interpret that value as an option. Similarly, branch names, package names, queries, or user inputs can collide with valid options.

Controls:

1. Place positional arguments after `--` when supported by the CLI.
2. For options taking values, use the CLI's official option-value syntax and keep values within their argument boundary as required by the parser.
3. Validate data against business formats. For example, branch names can be validated against Git ref rules; environment names can be restricted to an allowlist.
4. For paths, prefer APIs taking literal paths or `--literal-path` modes if provided by the tool; verify paths stay within the workspace or permitted directory.
5. Never assume `--` solves everything. It does not prevent path traversal, symlinks, tool-internal wildcard handling, or dangerous logic inside the CLI itself.
6. If a program lacks a safe way to receive data, use an appropriate library/API or write a small, tested wrapper with a strict input contract.

With Git, for instance, ref names should be validated with ref-checking tools before use in other commands. Quoting a branch string does not prove it is a valid ref, and adding `--` does not replace Git validation.

## 6. PowerShell and native programs on Windows

PowerShell follows different quoting and executable invocation rules than Bash. Double and single quotes have distinct meanings in PowerShell; the call operator `&` executes a designated executable path; arrays hold argument lists. However, how PowerShell passes arguments to native executables also depends on PowerShell version and the executable's own parsing logic.

Example invoking a native program with a fixed executable and separate arguments:

```powershell
$exe = 'C:\Tools\validator.exe'
$label = $env:PR_TITLE
$inputPath = $env:INPUT_PATH

$arguments = @('--label', $label, '--input', $inputPath)
& $exe @arguments

if ($LASTEXITCODE -ne 0) {
    throw "validator failed with exit code $LASTEXITCODE"
}
```

The `$arguments` array keeps values separate on the PowerShell side. Yet the native executable still runs its own parser, so verify how it handles spaces, quotes, and `-`-prefixed values. If the CLI supports `--`, place the delimiter accurately per its documentation. Never assume all Windows programs parse options identically.

Notes when writing PowerShell for pipelines:

- Use fixed executables and the `&` call operator; avoid building command strings and calling `Invoke-Expression`.
- Use arrays to assemble arguments and pass them via splatting (`@arguments`) where appropriate.
- Use `-LiteralPath` on cmdlets that support it to prevent unintended wildcard expansion in paths.
- Check `$LASTEXITCODE` after invoking native executables; `$?` reflects the most recent PowerShell command status and does not replace native exit code checks in all cases.
- Use `ValidateSet`, typed parameters, or allowlists for values with well-defined valid domains.
- Test with strings containing spaces, quotes, Unicode, wildcard characters, and leading hyphens.

Never use `Invoke-Expression` with data from pull requests or webhooks. It instructs PowerShell to parse a string as code and reintroduces command injection risk.

## 7. Passing untrusted data into CI workflows safely

CI platforms commonly provide contexts and expressions to read pull request titles, commit messages, branch names, or dispatch inputs. Check how the platform evaluates expressions and when substitution occurs.

General safer pattern:

```yaml
steps:
  - name: Process user input
    env:
      USER_VALUE: "${{ event.input }}"
    run: |
      ./ci/process-input.sh "$USER_VALUE"
```

In this pattern, the expression is assigned to a step environment variable instead of injected into script code. The shell script receives the value as a single quoted argument. Continue guarding against option injection in the target program and never grant secrets or write rights to jobs that only process untrusted data.

If inputs must be passed via files, write them via platform-safe mechanisms and read files strictly as data. Avoid creating temporary scripts by concatenating user content into code files. When passing outputs between jobs, verify producer source, run ID, schema, and write permissions; outputs produced by untrusted jobs do not automatically become trusted data.

For webhooks, verify signatures and event sources before using data to trigger actions. Signatures authenticate the source per integration mechanics, yet do not turn every payload field into safe commands; structure, size, types, and individual field values still require validation.

## 8. Validating inputs for their intended purpose

Quoting and argument separation protect data transfer boundaries; validation determines whether data is valid in business logic. Define value domains for each input type.

| Data type | Checks to apply | Avoid |
|---|---|---|
| Branch/tag/ref | Validate ref syntax and allowed branch/tag policy | Arbitrary string concatenation into Git commands or conditionals. |
| Environment name | Allowlists like `dev`, `staging`, `production`; verify requester rights | Using raw inputs directly to pick cloud roles or accounts. |
| File path | Constrain to expected directory, check canonical paths and symlinks per policy | Believing quotes or `--` prevent path traversal. |
| Package/image name | Validate registry, namespace, repository, and digest/tag per policy | Letting inputs freely choose registries or deployable images. |
| Counts/durations | Parse as numbers, enforce min/max and units | Passing strings into parameters able to trigger syntax or out-of-range values. |
| Job/target name | Pick from predefined list and check permissions | Using inputs to create arbitrary resource or target names. |
| Text/query content | Bound size, encoding, and business contract; pass via args or stdin | Direct interpolation into scripts or uncontrolled options. |

Do not "sanitize" by stripping a few dangerous characters and continuing with the altered string. That approach easily misses syntax variants and can change data meaning. Define permitted formats, reject out-of-contract values, or map inputs onto controlled internal values.

## 9. Passing via stdin or files when data is unsuitable as arguments

Long, multi-line, or special-character-heavy data should be passed via `stdin` or files instead of command-line arguments. This avoids certain quoting issues and argument-length limits, though it does not eliminate content validation requirements.

Bash example:

```bash
printf '%s' "$USER_VALUE" | trusted-parser --input -
```

PowerShell example:

```powershell
$env:USER_VALUE | & 'C:\Tools\trusted-parser.exe' '--input' '-'
if ($LASTEXITCODE -ne 0) {
    throw "trusted-parser failed"
}
```

Use `-` for stdin only if the program supports it. When using temporary files, create them in job-private directories, restrict file permissions, avoid user-chosen filenames, and delete them after completion. Programs reading stdin can still interpret contents as expressions, queries, or configs; use safe parsers and restrict capabilities accordingly.

## 10. End-to-end example: validating a pull request title

Suppose a workflow needs to validate a pull request title and save the result. A sound design keeps the workflow script fixed, passes the title via environment, uses separate arguments, and prevents values from becoming options.

Illustrative workflow:

```yaml
steps:
  - name: Validate pull request title
    env:
      PR_TITLE: "${{ event.pull_request.title }}"
    run: |
      ./ci/validate-title.sh "$PR_TITLE"
```

Illustrative Bash script:

```bash
#!/usr/bin/env bash
set -euo pipefail

title="${1:?title is required}"

if [[ ${#title} -gt 200 ]]; then
  echo "title is too long" >&2
  exit 2
fi

if ! [[ "$title" =~ ^[A-Za-z0-9[:space:][:punct:]]+$ ]]; then
  echo "title contains unsupported characters" >&2
  exit 2
fi

exec title-checker --title "$title"
```

In this example, the script checks length and character range against an illustrative rule. If `title-checker` has a parser supporting explicit option-value pairing, `--title "$title"` keeps option name and value as two arguments; if the parser could mistake values starting with hyphens as new options, use `--title=value` syntax or end-of-options markers per CLI docs. If titles must allow full Unicode characters, replace the regex with validation matching business rules instead of dropping characters arbitrarily.

This example must also run on an isolated runner with read-only rights and zero release secrets. A properly quoted script can still contain logic bugs or dangerous CLI calls; safe data passing does not replace authorization and isolation.

## 11. Testing quoting and option parsing

Tests should verify not just that the script succeeds, but the exact count and content of arguments received by the program. A stub program in a test environment can record each argument individually and compare against expected inputs.

| Test input | Vulnerability to catch | Expected outcome |
|---|---|---|
| `value with spaces` | Word splitting | Program receives a single argument when the contract expects one value. |
| `*` or `file?.txt` | Pathname expansion | Wildcard characters pass literally when data must remain literal. |
| `--help` or `-o` | Option injection | Value is handled as data/positional argument per contract, not triggering unintended options. |
| Single and double quotes | Altered quote boundaries | Script spawns no extra commands and argument counts remain unchanged. |
| Semicolons, `$()`, or backticks | Command substitution/operator injection | Content passes intact as data and is never executed. |
| Slashes and `../` | Path traversal | Paths outside permitted directories are rejected. |
| Unicode and multi-line strings | Encoding and newline handling | Data preserves encoding and does not break protocol structure. |
| Empty string | Missing value or dropped argument | Program clearly distinguishes empty strings from omitted parameters. |
| Very long values | Environment/`argv` limits | Bounded per policy or safely routed via stdin/files. |

In CI, test values passed through expressions, environment variables, cross-job outputs, and artifact files. Verify that data does not appear in logs as secrets or get written to broadly accessible files. Option injection tests must use the exact CLI and deployed version, as different parsers handle `--` or option-values differently.

## 12. Review checklist

- [ ] Identified all input sources controllable by users or external systems.
- [ ] Distinguished YAML quoting, template expansion, shell quoting, and CLI option parsing.
- [ ] Never interpolate untrusted data directly into workflow script bodies.
- [ ] Never use `eval`, `Invoke-Expression`, or nested shells with input data.
- [ ] Quote shell variables and preserve individual argument boundaries; use arrays and `"$@"` where appropriate.
- [ ] Use `--` only when supported by the CLI and placed properly; test option injection separately.
- [ ] Validate branches/refs, environments, paths, packages, and targets against allowlists or clear contracts.
- [ ] Use APIs/libraries or safe stdin/files when data is long or complex.
- [ ] Check exit codes of native executables and distinguish execution errors from business errors.
- [ ] Jobs handling untrusted inputs run with least privilege, isolated runners, and zero release secrets.
- [ ] Tested inputs with spaces, wildcards, quotes, shell metacharacters, hyphens, Unicode, and empty strings.
- [ ] Logs, outputs, and artifacts do not leak sensitive data or become command sources for privileged jobs.

Proper quoting preserves data boundaries when traversing shells; argument separation keeps values distinct; validation constrains data to contracts; and option injection controls stop CLIs from treating data as control flags. Combining these layers with least privilege and isolated runners lets pipelines process external inputs without turning inputs into unintended execution.
