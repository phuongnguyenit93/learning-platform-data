# Listing Commands, Syntax, Results, and Exit Codes to Preserve

When upgrading Spring Shell, the most visible changes are usually annotations, how commands are registered, or runner configuration. However, what users and scripts depend on is the CLI contract: command names, aliases, how arguments are passed, default values, output content, the stream receiving the output, and the process exit code.

A command that still compiles after migration is not necessarily compatible. Changing an option from optional to required can break existing scripts; changing a default can produce different results; printing an extra banner to stdout can prevent JSON pipelines from parsing; changing an exit code can cause CI to misinterpret a command as successful.

This lesson guides you through building a CLI contract inventory before upgrading, capturing the behavior of the current version, classifying compatibility changes, and verifying the new version with the same set of scenarios. The scope is Spring Shell in Java/Spring applications; the principles also apply to CLIs invoked from shell scripts, CI, schedulers, runbooks, and automation tools.

## 1. Treat the CLI as a Public Interface

A command line interface is the interface between the application and external callers. Callers can be:

- Users typing commands in the REPL.
- Shell scripts or batch files.
- CI/CD pipelines.
- Cron, Task Scheduler, or scheduling systems.
- Another application invoking the executable.
- Operations documentation and runbooks.
- Test suites or deployment support tools.

These callers typically do not know about the internal Java code. They only rely on observable behavior: whether the command exists, how parameters are parsed, where the output goes, and what code the process returns.

Therefore, before changing the implementation, document the **external contract**. You can change command registration from annotations to the registration API, but unless intentionally breaking compatibility, users should still be able to invoke the same command names and receive the same results.

A migration can be considered compatible when previously valid callers continue to operate with the same semantics, the same output contract, and the same exit behavior.

## 2. Identify Caller Scope Before Taking Inventory

Not every command is invoked in the same way. One command may be used in the REPL without appearing in scripts; another may only be invoked from CI.

Before building the table, identify:

| Caller | Usage | What to preserve |
|---|---|---|
| REPL user | Types commands, reads prompts and output | Name, help, completion, interactivity |
| Shell script | Invokes executable with arguments | Syntax, stdout/stderr, exit code |
| CI pipeline | Runs commands inside a job | Exit code, timing, machine-readable output |
| Scheduler | Runs periodically | No prompt dependency, timeout, idempotency |
| Runbook | Operators copy commands | Option names, defaults, error messages |
| Other tools | Parses JSON/CSV or invokes commands | Output schema and field order if guaranteed |

Look for evidence from sources maintained in the development workflow: scripts, pipelines, operations documentation, scheduler configurations, command examples in product documentation, and usage logs if access is permitted. Ask the automation owner when a command's behavior is unclear.

Do not rely solely on the command list printed by the shell's help command. A command might be hidden from help while still being called from scripts; conversely, a command shown in help might be intended only for manual interaction.

## 3. Build an Inventory for Every Command

Each command needs a record that can be compared between the old and new versions.

Basic fields:

| Group | Fields to record |
|---|---|
| Identity | Command key, aliases, group, visible/hidden state |
| Input | Arguments, options, short aliases, position, data types |
| Constraints | Required/optional, defaults, arity, repeatable values |
| Parsing | Quoting, escaping, enum, boolean, and conversion rules |
| Output | Result type, format, schema, stdout/stderr |
| Errors | Validation, exception mapping, messages |
| Process | Exit codes on success/failure |
| Mode | REPL, non-interactive, script |
| Side effect | Read/write, delete, API calls, transactions |
| Consumer | Users, scripts, CI, schedulers, or other systems |

Example inventory:

| Command key | Primary caller | Key inputs | Result | Exit contract |
|---|---|---|---|---|
| **project list** | Users, CI | **--limit**, **--format** | List of projects | 0 on success |
| **project show** | Script | Required **--id** | Single project or not found error | Existing code when not found |
| **project create** | Users, pipeline | **--name**, **--owner** | New ID and status | 0 or validation code |
| **project delete** | Runbook | **--id**, **--force** | Deletion confirmation | Preserve rejection/deletion codes |
| **system health** | Scheduler | None | Machine-readable result | 0 if healthy, non-zero if unhealthy |

The values in the table only illustrate how to record an inventory. In an actual migration, replace them with the commands, options, and codes that exist in your application.

### 3.1. Record Both Aliases and Command State

The command name is part of the interface. If a command has multiple aliases, you must record each alias and which callers use it.

Example with legacy annotations:

~~~java
@ShellMethod(
        key = {"project list", "projects"},
        value = "List projects.")
public String listProjects() {
    // ...
}
~~~

The inventory should record:

| Primary command | Alias | Existing invocations |
|---|---|---|
| **project list** | **projects** | **project list**, **projects** |

Do not arbitrarily remove an alias just because the old alias no longer appears in the documentation. Long-lived scripts may still invoke that alias.

Explicitly note whether a command is hidden from help, restricted by profile, or dependent on an availability condition. Changing registration conditions can cause a command to disappear in production even though the code still compiles.

## 4. Inventory Input Syntax in Detail

Do not only record option names. Record the exact parser semantics that callers rely on.

### 4.1. Arguments and Options

Distinguish positional arguments from named options:

~~~text
project show 101
project show --id 101
~~~

The two syntaxes may invoke the same use case, but they are not equivalent to a script. If old callers pass a positional argument, the migration must not silently require a new option unless there is already a plan to migrate callers.

### 4.2. Required, Optional, and Defaults

Example:

~~~java
@ShellMethod(key = "project list")
public String list(
        @ShellOption(defaultValue = "20") int limit) {
    // ...
}
~~~

Contract details to record:

- Can the limit option be omitted?
- What is the current default?
- Is 0 a valid value?
- How are negative numbers handled?
- If a caller passes the option multiple times, is the first value used, the last value used, or an error reported?
- If the option is missing, does the error occur in the parser or inside the command?

Changing the default from 20 to 50 may not fail compilation, but it changes results and system load. Defaults are part of the contract.

### 4.3. Data Types and Conversion

Specify the Java type and how tokens are converted:

| Input | Target type | What to check |
|---|---|---|
| **--id 101** | **Long** | Non-numeric strings |
| **--active true** | **boolean** | Case sensitivity handling |
| **--status ACTIVE** | Enum | Enum names and aliases |
| **--created-after 2026-01-01** | **LocalDate** | Format and timezone if applicable |
| **--tag a --tag b** | Collection | Is option repetition supported? |

A custom converter can change behavior without altering the command signature. Therefore, save both valid and invalid sample inputs.

### 4.4. Quoting, Escaping, and Whitespace

Record the cases callers may use:

~~~text
project create --name "inventory api"
project create --name inventory-api
project search --query "status:active owner:platform"
~~~

Check how the parser handles:

- Values containing spaces.
- Single quotes and double quotes.
- Backslashes and escape characters.
- Empty strings.
- Leading/trailing whitespace.
- Unicode.
- OS shell special characters.

The syntax a user types in the REPL may differ from how an OS script passes an argument array. Test both if the application supports both modes.

## 5. Document the Output Contract

A command's result is not just the string returned from a method. Callers may depend on format, stream, encoding, and data ordering.

Document:

- Whether the output is text, table, JSON, CSV, or file.
- Which fields are required and their data types.
- Whether there is a header.
- Whether row order and field order are guaranteed.
- How empty results are displayed.
- Whether there is a banner, prompt, or ANSI colors.
- Whether the output ends with a trailing newline.
- Whether encoding is UTF-8 or something else.
- Which stream receives diagnostics and warnings.

Example JSON contract:

~~~json
{
  "id": 101,
  "name": "inventory-api",
  "status": "ACTIVE"
}
~~~

If a script parses JSON from stdout, even a single banner line or interleaved log line can break the parser.

A generally useful separation is:

| Stream | Content |
|---|---|
| stdout | Primary command result, suitable for callers to read or parse |
| stderr | Warnings, diagnostics, and error messages |
| File | Exported artifacts, reports, or large datasets |

If the old version prints error messages to stdout, that is still current behavior that callers may depend on. You may want to fix that design, but treat it as a controlled change and check callers before switching streams.

### 5.1. Distinguish Display Output from Machine-Readable Output

A command may support two formats:

~~~text
project list --format table
project list --format json
~~~

Specify:

- Default format.
- Valid format names.
- JSON schema or CSV columns.
- Nulls, missing fields, and empty values.
- Date/time representation and timezone.
- Result ordering.
- How errors are reported when the format is invalid.

Avoid letting banners, ANSI colors, or progress spinners appear in machine-readable output if the contract promises that stdout is pure JSON/CSV.

## 6. Define the Exit Code Contract

Exit codes are one of the most important parts for scripts and CI. A command might print an error message while the process still returns 0; pipelines may then mark the job as successful.

Separate two concepts:

- **Command result:** the result of a single command inside the REPL or script runner.
- **Process exit code:** the code the operating system receives when the process terminates.

In the REPL, a failing command does not necessarily terminate the entire process. The user can continue entering other commands. In non-interactive mode, the process typically exits after the invocation; in that case, the process exit code is what automation checks. Script mode can run multiple commands, so you must document the rules when one command fails.

### 6.1. Tabulate Current Exit Codes

An example contract can be documented as follows:

| Exit code | Meaning | Caller handling |
|---:|---|---|
| 0 | Success | Use output |
| 2 | Invalid syntax or arguments | Fix invocation |
| 3 | Resource not found | Check ID or data |
| 4 | Insufficient permissions | Check credentials/roles |
| 5 | External system error | Can retry per policy |
| 10 | Operation rejected by business rules | Handle preconditions before calling |

These codes are only examples. Record the exact codes emitted by your application; do not copy the example table into production blindly.

### 6.2. Identify Where Exit Codes Are Generated

In a Spring Boot application, exit codes can be produced by mechanisms such as **ExitCodeGenerator** or **ExitCodeExceptionMapper**. The Spring Shell runner and exception handling also affect how command errors are processed.

During migration, check:

- Does the command return a normal result or throw an exception?
- Does an exception resolver turn errors into output?
- Are there **ExitCodeGenerator** beans?
- Are there **ExitCodeExceptionMapper** beans?
- Does any code call **SpringApplication.exit(...)**?
- Does the runner stop on the first error?
- Does custom logic call **System.exit(...)**?

Do not infer the process exit code solely from the exception type or output text. Run the real executable and read **Process.exitValue()**.

### 6.3. Do Not Reuse Exit Codes for Different Meanings

If code 3 currently means "resource not found", do not change it to "database error" just because an internal enum was reordered.

Callers often have logic like:

~~~bash
project-cli project show --id 999
status=$?

if [ "$status" -eq 3 ]; then
  echo "Project does not exist"
elif [ "$status" -ne 0 ]; then
  echo "Unexpected failure" >&2
  exit "$status"
fi
~~~

Changing exit codes can cause callers to take the wrong branch, even if the message remains the same.

## 7. Document Script Mode Behavior

A script file can contain multiple commands. The contract needs to answer:

- Through which option or runner is the script accepted?
- In what order are commands executed?
- Does a failed command stop the script?
- Does it continue with the next command?
- Is the final exit code from the last command, the first failure, or aggregated?
- How is the output of each command combined?
- Is the prompt disabled?
- Can input be read from stdin?

Example script:

~~~text
project create --name inventory-api
project show --id 101
project list
~~~

If the new version changes from "stop on first error" to "continue running", a script can leave the system in a different data state. This is a semantic change, not just a runner change.

Create dedicated tests for:

1. All commands succeed.
2. The first command fails.
3. A middle command fails.
4. The last command fails.
5. Blank lines or comments are present.
6. Input requiring a prompt is present.
7. The script exits with the specified exit code.

## 8. Document Side Effects and Retry Safety

Commands can modify external state. The migration contract should clearly state actions and consequences:

| Command | Side effect | Questions to answer |
|---|---|---|
| **project list** | Reads data | Is there default pagination or sorting? |
| **project create** | Creates record | Does re-running create a duplicate record? |
| **project delete** | Deletes data | Is confirmation or **--force** required? |
| **user sync** | Syncs external system | Is it safe to retry? |
| **report export** | Writes file | Is an existing file overwritten or a new name created? |

Do not inspect only output. Two versions might print the same message while performing different side effects.

For data-writing commands, check:

- Idempotency: is re-running with the same input safe?
- Transaction: does a mid-execution failure roll back?
- Partial success: can part of the data already be updated?
- Retry: can a timeout cause callers to re-run and create duplicate side effects?
- Confirmation: is there a confirmation prompt in interactive mode?
- Force option: does skipping confirmation retain the same meaning?

If changing side-effect semantics is necessary, document it clearly as a breaking change and provide guidance for callers.

## 9. Create a CLI Contract Manifest

You can store the inventory in a CSV, Markdown, or YAML file in your development workflow. The goal is for reviewers to see differences between the old and new versions.

Example manifest:

~~~yaml
commands:
  - key: "project show"
    aliases: []
    modes:
      - interactive
      - non-interactive
      - script
    arguments:
      - name: id
        position: 1
        type: long
        required: true
    options:
      - name: format
        aliases:
          - f
        type: enum
        values:
          - table
          - json
        default: table
    output:
      success:
        stream: stdout
        format: selected-by-format
      error:
        stream: stderr
    exitCodes:
      success: 0
      notFound: 3
    sideEffects:
      - read-project
~~~

This manifest only illustrates the data structure. There is no need to turn the manifest into a Spring Shell runtime configuration. It can serve as a contract document to generate test cases, review migrations, or compare versions.

A good manifest can link each command to:

- The command owner.
- Scripts or pipelines calling the command.
- Test cases protecting the contract.
- Usage documentation.
- The version in which an alias or option was introduced.
- The planned removal version for an alias if there is a deprecation policy.

## 10. Save a Baseline of the Current Version

Before changing code, run the currently released version and record its behavior. This serves as the baseline for comparison.

For each command, save:

- The exact invocation and argument array.
- The actual exit code.
- Raw stdout.
- Raw stderr.
- Observable side effects.
- Results with valid input.
- Results with invalid input.
- Results with empty or non-existent data.
- Behavior in each supported mode.

Example fixture structure:

~~~text
cli-contract/
├── manifest.yml
├── cases/
│   ├── project-list-default/
│   │   ├── args.txt
│   │   ├── stdout.txt
│   │   ├── stderr.txt
│   │   └── exit-code.txt
│   ├── project-show-not-found/
│   │   ├── args.txt
│   │   ├── stdout.txt
│   │   ├── stderr.txt
│   │   └── exit-code.txt
│   └── project-create-duplicate/
│       ├── args.txt
│       ├── stdout.txt
│       ├── stderr.txt
│       └── exit-code.txt
└── README.md
~~~

Fixtures do not always need to store the entire output verbatim. If output contains timestamps, random IDs, or temporary paths, split out the stable parts into assertions and normalize intentionally.

Do not suppress differences just to make tests pass. Every normalization must be explained: which field is dynamic, why it is dynamic, and whether callers depend on that field.

## 11. Classify Compatibility Changes

Before migrating, agree on the compatibility level the release must maintain.

| Level | Example | Action |
|---|---|---|
| Preserved | Same command key, options, defaults, output, and exit code | Regression tests must pass |
| Additive | Adding an optional option or new alias | Verify old defaults remain unchanged |
| Deprecated | Marking an old alias for removal | Maintain alias during announced window |
| Breaking | Renaming command, changing default, removing option, changing schema or exit code | Clear versioning and migration guide |

An additive change is only truly compatible if it does not cause old callers to interpret inputs differently. For example, adding an optional option whose name conflicts with a positional argument can change how the parser interprets the command.

### 11.1. Safe Command Renaming

If you need to rename **project list** to **project ls**, keep the old alias during the transition period:

~~~java
@ShellMethod(
        key = {"project ls", "project list"},
        value = "List projects.")
public String listProjects() {
    // ...
}
~~~

Then:

1. Announce the new name.
2. Keep the old name as an alias.
3. Log a deprecation warning if appropriate.
4. Check usage logs or caller inventory.
5. Only remove the alias in a release that announces a breaking change.

If the new registration model does not allow declaring aliases the same way, register both command keys and point them to the same use case. What must be preserved is the invocation behavior, not a specific annotation.

## 12. Keep the Contract When Changing Command Registration

Spring Shell can change how commands are declared across versions: legacy annotations, new registration APIs, or bean configurations. Implementation migration may require:

- Migrating annotations and metadata.
- Migrating option binding.
- Migrating converters.
- Migrating validation.
- Migrating result handlers.
- Migrating exception resolvers.
- Migrating availability providers.
- Updating runners or interaction modes.

After migrating, verify each field in the manifest. Do not treat the mere existence of the Java method as proof that the old command is still registered.

Example old contract:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(
            key = "project show",
            value = "Show a project.")
    public String show(
            @ShellOption("--id") Long id) {
        return projectService.show(id);
    }
}
~~~

Even if the new registration method differs, the command must still accept **project show --id 101** if that is the public syntax to preserve. Verify with tests sending the exact tokens like old callers, rather than only calling the new method directly.

## 13. Build Regression Tests for Command Syntax

Create test cases for each row in the manifest:

| Case | Input | Result to verify |
|---|---|---|
| Default option | Omit option | Default unchanged |
| Explicit option | Pass valid value | Value bound correctly |
| Missing required | Omit required option | Error equivalent to contract |
| Invalid conversion | Pass wrong type | Service not called if parser rejects |
| Alias | Call old name | Still works during compatibility period |
| Quoted value | String with spaces | Received intact |
| Repeated option | Pass option multiple times | Semantics preserved |
| Unknown option | Non-existent option | Clear error, business logic not run |

With Spring Shell test support, you can use **@ShellTest**, **ShellTestClient**, and **ShellAssertions** to run commands in a simulated shell session. These tests verify the parser, command registration, and screen output inside the Spring context.

Example non-interactive test:

~~~java
@ShellTest
class ProjectCommandContractTests {

    @Autowired
    ShellTestClient client;

    @Test
    void oldCommandSyntaxRemainsAvailable() {
        var session = client.nonInterative(
                "project", "show",
                "--id", "101")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Project 101"));
    }
}
~~~

The non-interactive method name depends on the Spring Shell version. In the 3.1.x branch, the provided API has the spelling **nonInterative**; starting from 3.4.2, **nonInteractive** is available and the old name is deprecated. Use the API matching your project's dependency.

Shell session tests do not replace process tests when you need to verify the operating system exit code.

## 14. Regression Tests for stdout, stderr, and Exit Codes

To test the process contract, run the real executable in a separate process. Read stdout, stderr, and the exit code independently.

JUnit example using file redirection to avoid deadlocks when the process writes large amounts of data:

~~~java
@Test
void missingProjectKeepsProcessExitContract() throws Exception {
    Path stdout = tempDir.resolve("stdout.txt");
    Path stderr = tempDir.resolve("stderr.txt");

    Process process = new ProcessBuilder(
            javaExecutable,
            "-jar",
            cliJar.toString(),
            "project", "show",
            "--id", "999")
            .redirectOutput(stdout.toFile())
            .redirectError(stderr.toFile())
            .start();

    boolean finished = process.waitFor(15, TimeUnit.SECONDS);
    if (!finished) {
        process.destroyForcibly();
        process.waitFor(5, TimeUnit.SECONDS);
        fail("CLI process did not finish within timeout");
    }

    int exitCode = process.exitValue();
    String out = Files.readString(stdout);
    String err = Files.readString(stderr);

    assertThat(exitCode).isEqualTo(3);
    assertThat(out).doesNotContain("Project 999");
    assertThat(err).contains("Project 999 was not found");
}
~~~

The example assumes the test fixture already provides **tempDir**, **javaExecutable**, **cliJar**, and JUnit/AssertJ imports; code 3 and the message are illustrative contract values and must be replaced with your real baseline.

Use a timeout to prevent tests from hanging if the process does not exit. Reading stdout and stderr from files after the process exits prevents deadlocks that can occur if a pipe fills up while the test only waits on the process.

For successful commands, add tests verifying exit code 0 and correct output. For parser, validation, not-found, and system errors, verify the exact documented exit codes.

## 15. Compare Output According to the Guaranteed Level

Not every byte in the terminal is part of the contract. Determine which parts are stable data and which are presentation details that may change.

| Output | How to verify |
|---|---|
| Public JSON schema | Parse JSON and compare fields/values |
| CSV export | Check header, delimiter, encoding, and data |
| Human-readable table | Check important columns and values |
| Current timestamp | Check format or range, do not hardcode point in time |
| ANSI color | Only verify if color is a product requirement |
| Prompt | Verify in interactive tests if callers depend on it |
| Banner | Verify separately; prevent banners from intruding on JSON stdout |

If JSON output can change field ordering and the schema does not require ordering, parse JSON and compare structures instead of comparing raw strings. For CSV, column order usually matters and should be verified explicitly.

Do not normalize newlines, whitespace, or ANSI too broadly. If callers actually parse output using exact strings or shell tools, those details may be part of the real contract.

## 16. Verify Behavior Across All Three Execution Modes

A command might work properly in the REPL but fail in non-interactive mode because prompts or runners differ.

Create a test matrix:

| Behavior | Interactive | Non-interactive | Script |
|---|---|---|---|
| Command key | Verify | Verify | Verify |
| Option parsing | Verify | Verify | Verify |
| Prompt | Allowed | Must not depend on | Must be defined |
| Output | Screen | stdout/stderr | Aggregated per script |
| Errors | User can continue | Process exits | Stop/continue per contract |
| Exit code | Process terminates | Critical | Aggregation rule |

If a command requires confirmation, define clearly:

- Does interactive mode prompt for confirmation?
- Does non-interactive mode require **--force** or a confirmation option?
- How does script mode handle prompts?
- When input is missing, does the command fail or use a default?

Do not let automation hang on an unanswerable prompt.

## 17. Check Defaults and Configuration Changes

The same command can return different results due to profiles or environment variables. During migration, record configurations that may affect the contract:

- Default limit or page size.
- Default output format.
- Locale and timezone.
- Encoding.
- API endpoints and timeouts.
- Feature flags or availability conditions.
- Interactive/non-interactive runners.
- Banners, colors, and logging.

Run tests with both default configuration and production configuration. If commands are invoked under multiple profiles, check which profiles alter behavior.

Do not place secrets or credentials in fixtures. Use test credentials and mock services when testing command contracts.

## 18. Step-by-Step Migration Process

You can organize the migration into reviewable steps:

1. **Inventory:** list commands, aliases, inputs, outputs, exit codes, and callers.
2. **Baseline:** run the current version, capture output/exit codes, and necessary side effects.
3. **Risk review:** flag commands used by scripts or CI; prioritize protecting those commands.
4. **Implementation mapping:** map registration, options, converters, validation, result handlers, and exception handlers to the new APIs.
5. **Contract tests:** run the same set of inputs against the new implementation.
6. **Process tests:** verify stdout/stderr, process exit codes, and timeouts.
7. **Mode tests:** verify interactive, non-interactive, and script modes if the product supports them.
8. **Differential review:** classify every difference as preserved, additive, deprecated, or breaking.
9. **Documentation:** update help, examples, runbooks, and migration guides.
10. **Release:** publish only once intentional differences have been handled by callers.

If the migration is large, split it by command group instead of changing everything at once. Each group needs its own set of contract tests to pinpoint regressions easily.

## 19. Use Differential Testing Between Old and New Versions

A strong verification technique is running the same input against both artifacts:

~~~text
Input case A -> old CLI -> stdout-old, stderr-old, exit-old
Input case A -> new CLI -> stdout-new, stderr-new, exit-new
                         |
                         v
                  Compare contract
~~~

Compare:

- Does the exit code match the baseline?
- Does stdout have the same schema and semantics?
- Did stderr change in a way that affects callers?
- Are the side effects identical?
- Does the command finish within timeout?
- Do old aliases still work?

If a difference is acceptable, document the reason and write a dedicated test for the new behavior. Do not automatically update all golden files just because the new snapshot differs from the old one; understand the difference first.

For dynamic data, use fixed fixtures or intentionally normalize dynamic fields. For databases, establish an identical initial state for both runs.

## 20. Manage Deprecations and Breaking Changes

When a contract change is needed, include a transition period:

- Add the new command key or option.
- Keep the old name as an alias if feasible.
- Emit a deprecation warning via stderr or help without breaking machine-readable output.
- Update runbooks and example scripts.
- Track which callers have migrated.
- Announce the version in which the alias will be removed.
- Maintain a migration guide with before/after examples.

A change is considered breaking when previously valid callers must modify their invocations to continue working. The following changes are usually breaking:

- Removing or renaming a command key.
- Removing an alias.
- Changing an option name or short alias.
- Changing an optional option to required.
- Changing a default in a way that alters results.
- Changing data types or conversion rules.
- Changing output schema or stream.
- Changing an exit code or its meaning.
- Changing script stop-on-error behavior.
- Changing side effects or idempotency.

Do not call a change "just a refactor" if scripts or users have to modify their commands.

## 21. Common Migration Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Only checking if code compiles | Commands may no longer be registered | Test command keys via the shell |
| Dropping old aliases | Long-lived scripts fail | Alias transition |
| Silently changing defaults | Output or system load changes | Test defaults |
| Changing stdout/stderr | Parsers or pipelines break | Process contract tests |
| Testing messages only, skipping exit code | CI marks success/failure incorrectly | Read **Process.exitValue()** |
| Testing REPL only | Scripts may hang on prompts | Test each execution mode |
| Ignoring hidden commands | Automation calling old commands fails | Inventory hidden commands too |
| Changing converters | Old inputs interpreted differently | Test valid and invalid tokens |
| Auto-updating golden snapshots | Masks regressions | Review every diff |
| Changing script execution order | Side effects change | Test multi-command scripts |
| Missing timeouts | Processes may hang | Process tests with timeouts |
| Ignoring idempotency | Retries create duplicate data | Test side effects and retries |

## 22. Exercise: Preserving the Project CLI Contract

Suppose the application currently has:

~~~text
project list [--limit N] [--format table|json]
project show --id ID
project create --name NAME --owner OWNER
project delete --id ID [--force]
~~~

Perform the following:

1. Create a manifest for the four commands.
2. Document aliases, options, types, required/default values, and formats.
3. Identify primary callers for each command.
4. Run the old version with valid and invalid inputs.
5. Save stdout, stderr, and exit codes.
6. Document side effects of create/delete.
7. Migrate the registration API or Spring Shell version according to the project goal.
8. Re-run the same inputs on the new version.
9. Compare output, exit codes, and side effects.
10. Keep old aliases or create a deprecation plan if command names change.
11. Write process tests for a success case and critical errors.
12. Update help, runbooks, and the migration guide.

Final review table:

| Contract | Old baseline | New version | Conclusion |
|---|---|---|---|
| Command key |  |  | Preserved / changed |
| Alias |  |  | Preserved / deprecated |
| Required options |  |  | Compatible / breaking |
| Default values |  |  | Preserved / changed |
| Output schema |  |  | Compatible / breaking |
| stdout/stderr |  |  | Compatible / breaking |
| Exit codes |  |  | Compatible / breaking |
| Script error policy |  |  | Compatible / breaking |
| Side effects |  |  | Compatible / breaking |

Do not conclude that a migration is compatible just because all unit tests pass. The contract must be verified through real CLI invocation paths.

## 23. Pre-Release Checklist

- [ ] Listed all registered commands, including hidden commands.
- [ ] Recorded aliases and callers using each alias.
- [ ] Recorded positional arguments, options, short aliases, and data types.
- [ ] Recorded required, optional, defaults, and arity.
- [ ] Verified conversion, quoting, escaping, and repeated options.
- [ ] Documented output format, schema, stdout, and stderr.
- [ ] Documented validation and error messages.
- [ ] Documented exit codes and the meaning of each code.
- [ ] Distinguished command results from process exit codes.
- [ ] Documented script behavior when a command fails.
- [ ] Documented side effects, transactions, and retry semantics.
- [ ] Ran baseline on the old artifact.
- [ ] Ran the same input suite on the new artifact.
- [ ] Have both shell tests and process-level tests.
- [ ] Have timeouts on process tests.
- [ ] Reviewed every golden output difference.
- [ ] Have a deprecation plan for old commands/options.
- [ ] Updated help, documentation, and runbooks.
- [ ] Clearly classified every breaking change.

## 24. Conclusion

Spring Shell migration is not just about swapping annotations or updating dependencies. You need to preserve the contract that users, scripts, and CI rely on: command keys, aliases, arguments, options, defaults, conversions, outputs, streams, exit codes, and side effects.

Take inventory before making changes, save a baseline of the current artifact, and re-run the same set of inputs on the new version. Use shell tests to verify registration, parsing, and screen output; use process tests to verify stdout, stderr, timeouts, and real exit codes. For script mode, clearly document execution order and how failures are handled when a command fails.

When differences occur, classify them as preserved, additive, deprecated, or breaking. Only release once all intentional changes have been verified and callers have a clear migration guide.

## References

- [Spring Shell 3.1.6 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.3 Reference: Command Registration](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/index.html)
- [Spring Shell 3.3 Reference: Legacy Annotation Registration](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html)
- [Spring Shell 3.3 Reference: Non-interactive Mode](https://docs.spring.io/spring-shell/reference/3.3/commands/non-interactive.html)
- [Spring Shell 3.3 Reference: Script Runner](https://docs.spring.io/spring-shell/reference/3.3/commands/script.html)
- [Spring Shell 3.1 API: ShellMethod](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellMethod.html)
- [Spring Shell 3.1 API: ShellOption](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellOption.html)
- [Spring Boot 3.1 API: ExitCodeGenerator](https://docs.spring.io/spring-boot/docs/3.1.x/api/org/springframework/boot/ExitCodeGenerator.html)
- [Spring Boot 3.1 API: ExitCodeExceptionMapper](https://docs.spring.io/spring-boot/docs/3.1.x/api/org/springframework/boot/ExitCodeExceptionMapper.html)
- [Spring Shell 3.1 API: ShellTestClient](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.html)
