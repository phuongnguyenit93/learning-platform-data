# Keeping Command Names, Options, and Output Types Stable for Script Callers

## 1. A command is a public contract

A command may be invoked directly by an operator, yet it can also become part of a script, CI/CD pipeline, or another automation tool. Once a script calls `inventory show --sku=SKU-001`, the command name, option names, value interpretation, and output format all become an interface the caller depends on.

Therefore, CLI design must consider both interactive users and automated callers. A stable command contract consists of five parts:

| Component | Questions to answer |
|---|---|
| Command name | Which words must the caller type, and is the command structure stable? |
| Input | What are the options, arguments, data types, default values, and validation rules? |
| Output | On success, what format, schema, and data types are returned? |
| Status | How do scripts distinguish success, input errors, and business errors? |
| Compatibility | When changes are needed, will existing callers continue working? |

Spring Shell provides mechanisms for declaring commands, parsing options/arguments, type conversion, help, and status handling. The application still needs to decide which parts of its behavior are committed to remain stable across releases.

## 2. Name commands with structure and maintainability

Choose command names that clearly describe the target object and action. A convention that scales well is **noun first, verb second**:

~~~text
inventory list
inventory show
inventory create
inventory update
inventory delete
~~~

Related commands can be placed in the same help group:

~~~java
@Component
class InventoryCommands {

    @Command(
            name = "inventory show",
            description = "Display product details",
            group = "Inventory")
    public String show(/* options */) {
        // Handle command
        return "...";
    }
}
~~~

In Spring Shell 4.x, the command name can be declared explicitly via `@Command`'s `name` attribute. Declare names explicitly instead of relying on automatically derived Java method names. Method names may change during internal refactoring, whereas the command name is part of the interface used by scripts.

Naming principles:

- Use the same structure across commands of the same kind, such as `user list`, `user show`, `user disable`.
- Use full, clear words; avoid arbitrary abbreviations or look-alike names such as `update` and `upgrade` if the two operations are easy to confuse.
- Do not change the meaning of a released command. If new behavior is needed, consider adding a new command.
- Declare explicit aliases when preserving an old name during a transition period. Do not rely on automatically accepting arbitrary prefix abbreviations.
- Document clearly which commands are meant for interactive users and which can be invoked from scripts if the two usages have different requirements.

Example keeping an alias for an old name during transition:

~~~java
@Command(
        name = "inventory show",
        alias = {"product show"},
        description = "Display product details",
        group = "Inventory",
        help = "Use inventory show --sku=<product-sku> to view details.")
public String show(/* options */) {
    return "...";
}
~~~

The `product show` alias still invokes the same command. Announce the new name in help and documentation, then schedule removal of the alias according to a published compatibility policy. Do not drop an alias abruptly in a minor release if user scripts may still depend on it.

## 3. Prefer clear named options

Spring Shell distinguishes **options** from **arguments**:

- Options are named inputs, such as `--sku=SKU-001` or `--format=json`.
- Arguments are positional inputs, such as `inventory show SKU-001`.

Named options are usually better suited for scripts because the syntax explicitly shows the meaning of each value. When adding a new parameter, existing scripts are far less disrupted than when changing the order of positional arguments.

Example declaring a command with options:

~~~java
@Command(name = "inventory show", description = "Display product details")
public String show(
        @Option(longName = "sku", required = true,
                description = "Product SKU to inspect") String sku,
        @Option(longName = "format", defaultValue = "plain",
                description = "Output format: plain or json") String format) {
    // Process data
    return "...";
}
~~~

Callers can pass options in two forms:

~~~text
inventory show --sku=SKU-001 --format=json
inventory show --sku SKU-001 --format json
~~~

Spring Shell 4.x also allows options and arguments to appear in different orders. Nevertheless, pick one consistent style in documentation and sample scripts so everyone can read them easily.

Values containing spaces must be quoted, such as `--name="Lan Nguyen"`. For boolean options, Spring Shell syntax requires an explicit value so the parser distinguishes options from arguments, such as `--enabled=true` or `--enabled=false`; do not assume writing `--enabled` alone suffices. Short names cannot be bundled together like `-abc`, so scripts should pass each option according to the documented syntax.

### When to use arguments?

Arguments fit a single primary value that always stays in the same position and is unambiguous, such as a file path or object identifier in a simple command. For commands with multiple parameters, prefer named options.

When using arguments, declare index and description clearly:

~~~java
@Command(name = "inventory show")
public String show(
        @Argument(index = 0, description = "Product SKU") String sku) {
    return "Viewing " + sku;
}
~~~

Do not change the order or meaning of released arguments. When adding a new input, adding a named option is much less risky than inserting a new positional argument into the middle of an existing argument list.

## 4. Keep option names, types, and default values consistent

Option names are part of the script interface. Choose meaningful long names, use the same name for the same concept across the entire application, and add short names only when genuinely convenient for interactive users.

| Convention | Example |
|---|---|
| Identifiers | `--sku`, `--user-id`, `--order-id` |
| Output format | `--format=plain`, `--format=json` |
| Pagination | `--limit=50`, `--offset=0` |
| Filtering | `--status=active`, `--from=2026-01-01` |
| Safety flags | `--dry-run=true`, `--force=true` |

Do not reuse the same option name with different data types or meanings across similar commands. For example, `--limit` should always represent the maximum record count, never a timeout in another command.

### Data types and conversion rules

Pick Java types matching the value domain:

- `String` for codes, names, paths, or text content.
- `int` or `long` for counts and limits within integer ranges.
- `BigDecimal` for monetary amounts or decimal numbers requiring exact precision.
- `LocalDate` for calendar dates without a time zone.
- `Instant` for absolute timestamps.
- An enum or controlled set of values for statuses with a finite domain.

Do not silently change the type or interpretation of a released option. For example, if `--limit` previously accepted an integer, do not turn it into a string with different syntax without a transition plan. Specify date formats, time zones, units of measurement, and valid ranges explicitly.

### Default values are public behavior

Default values directly affect scripts that omit the option. Changing the default of `--format` from `plain` to `json` can break existing scripts without any change to their command lines. Therefore:

- Choose sensible defaults and document them in help.
- Do not change the default of a released option in a compatible update if that change alters output or state.
- If new behavior is needed, add a new option or command, or require callers to specify the value explicitly.
- For high-impact options, avoid defaults that cause destructive actions or alter system state.

## 5. Example: a command with stable input and output

The example below defines a clean contract for `inventory show`. Callers always pass the product SKU with `--sku`; the default format is `plain`, while scripts can request JSON via `--format=json`.

~~~java
import com.fasterxml.jackson.annotation.JsonPropertyOrder;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Locale;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class InventoryCommands {

    private final ProductService productService;
    private final ObjectMapper objectMapper;

    InventoryCommands(ProductService productService, ObjectMapper objectMapper) {
        this.productService = productService;
        this.objectMapper = objectMapper;
    }

    @Command(
            name = "inventory show",
            description = "Display product details",
            group = "Inventory",
            help = "Example: inventory show --sku=SKU-001 --format=json")
    public String show(
            @Option(longName = "sku", required = true,
                    description = "Product SKU") String sku,
            @Option(longName = "format", defaultValue = "plain",
                    description = "Output format: plain or json") String format)
            throws JsonProcessingException {

        if (sku == null || !sku.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("--sku must consist of uppercase letters, digits, or hyphens");
        }

        Product product = productService.findBySku(sku);
        ProductOutput output = new ProductOutput(
                1,
                product.sku(),
                product.name(),
                product.availableQuantity());

        return switch (format.toLowerCase(Locale.ROOT)) {
            case "plain" -> "SKU: " + output.sku()
                    + "\nName: " + output.name()
                    + "\nAvailable quantity: " + output.availableQuantity();
            case "json" -> objectMapper.writeValueAsString(output);
            default -> throw new IllegalArgumentException(
                    "--format accepts only plain or json");
        };
    }
}

@JsonPropertyOrder({"schemaVersion", "sku", "name", "availableQuantity"})
record ProductOutput(
        int schemaVersion,
        String sku,
        String name,
        int availableQuantity) {
}
~~~

Notable points:

1. `name = "inventory show"` fixes the command name independently of the Java method name.
2. `--sku` is a required option and validates its format before calling the service.
3. `--format` defaults to `plain`; allowed values are constrained to `plain` or `json`.
4. JSON output uses a dedicated DTO with published field names and field order.
5. `schemaVersion` lets callers detect the output structure version when the data contract needs to evolve.

In a real application, define the SKU format according to business rules. The regex check in the example is an illustrative convention, not a universal rule for every system.

The example requires Jackson on the classpath so Spring Boot provides `ObjectMapper`. `Product`, `ProductService`, and `ProductNotFoundException` are sample application domain types that must be defined in an actual project.

## 6. Define output for humans and for machines

Default output usually serves human operators. Scripts need a format that can be parsed reliably. You can offer two clear modes:

| Mode | Purpose | Characteristics |
|---|---|---|
| `plain` | Direct human reading | Has labels, line breaks, and readable formatting. |
| `json` | Processing by scripts or other systems | Structured, with clear field names and data types. |

Terminal invocation examples:

~~~powershell
java -jar inventory-cli.jar inventory show --sku=SKU-001 --format=plain
java -jar inventory-cli.jar inventory show --sku=SKU-001 --format=json
~~~

Plain output:

~~~text
SKU: SKU-001
Name: Mechanical Keyboard
Available quantity: 18
~~~

JSON output:

~~~json
{"schemaVersion":1,"sku":"SKU-001","name":"Mechanical Keyboard","availableQuantity":18}
~~~

Once JSON is published for scripts, treat field names, data types, null semantics, units, and timestamp representations as part of the contract. Do not change `availableQuantity` from an integer to a string just for display formatting. Do not rename `sku` to `productCode` without a compatibility plan.

### Do not mix data with progress messages

If stdout contains JSON, an interleaved startup banner, progress line, or debug message makes it impossible for scripts to parse the result. Keep the primary output stream restricted to the committed payload. Route logs and diagnostics to the logging mechanism or a separate error stream according to application configuration.

For large results, consider JSON Lines (one JSON object per line) if scripts need streaming processing. Only choose JSON Lines when it is the explicitly documented format; do not switch from a single JSON object to multi-line output after callers already depend on the original structure.

Do not use an entity or record's default `toString()` as a machine-readable format. Create a dedicated output DTO so adding internal fields or changing Java implementation details does not accidentally alter the data scripts receive.

## 7. Design exit codes for scripts

Output text tells what happened; exit codes tell whether the process succeeded or failed. Scripts typically rely on exit codes to decide whether to run the next step or halt a pipeline.

In Spring Shell 4.x, `Command.execute(CommandContext)` returns `ExitStatus`. `ExitStatus` carries a code and description, with built-in statuses such as `OK`, `USAGE_ERROR`, `EXECUTION_ERROR`, and `AVAILABILITY_ERROR`. In non-interactive mode, the shell runner uses the execution status to determine the process exit code.

An example exit code convention for an application might look like:

| Code | Meaning | Script action |
|---:|---|---|
| `0` | Success | Proceed to the next step. |
| `1` | Unexpected execution error | Stop the pipeline and log the failure. |
| `2` | Invalid syntax or input data | Report configuration error or request parameter fix. |
| `4` | Requested resource not found | Handle the corresponding business branch. |

This is an example application convention; codes `1`, `2`, and `4` reflect application-chosen policy, not a claim that all Spring Shell setups use the exact same default table. Publish your actual exit code table and keep it stable across releases. Avoid using different codes for the same kind of error across similar commands.

You can use `ExitStatusExceptionMapper` to map exceptions to appropriate statuses:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class CliExitConfiguration {

    @Bean
    ExitStatusExceptionMapper cliExitStatusMapper() {
        return exception -> {
            if (exception instanceof IllegalArgumentException) {
                return new ExitStatus(2, "Invalid input data");
            }
            if (exception instanceof ProductNotFoundException) {
                return new ExitStatus(4, "Product not found");
            }
            return new ExitStatus(1, "Command execution error");
        };
    }
}
~~~

Attach the mapper to a command by bean name:

~~~java
@Command(
        name = "inventory show",
        description = "Display product details",
        exitStatusExceptionMapper = "cliExitStatusMapper")
public String show(/* options */) {
    // Look up product and build output
    return "...";
}
~~~

Never catch every exception and return `ExitStatus.OK`. Doing so tricks pipelines into thinking the command succeeded even when the operation failed. Distinguish input errors, expected business errors, and infrastructure failures; log enough detail for diagnostics without putting stack traces or secrets into standard output payloads.

## 8. Run in an automation-friendly way

Spring Shell supports interactive and non-interactive modes. In Spring Shell 4.x, interactive mode is enabled by default even when the process receives command-line arguments. To execute a command from process arguments, set:

~~~properties
spring.shell.interactive.enabled=false
~~~

This can be configured in `application.properties`, then invoked as:

~~~powershell
java -jar inventory-cli.jar inventory show --sku=SKU-001 --format=json
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
~~~

Bash example:

~~~bash
java -jar inventory-cli.jar inventory show --sku=SKU-001 --format=json
status=$?
if [ "$status" -ne 0 ]; then
    exit "$status"
fi
~~~

For scripts, commands must obtain all required data from options/arguments, configuration, or clearly defined input streams. Do not ask users to answer interactive prompts in the middle of a pipeline. If required data is missing, fail with a clear error explaining how to pass the corresponding option.

## 9. Evolve contracts without breaking scripts

When a CLI is used in automation, even a small change can break a workflow outside your control. Apply these principles:

- **Prefer additive changes:** add new options with sensible defaults or add new commands before removing old interfaces.
- **Do not repurpose option names:** if `--status` already means product status, do not change it to mean sync status.
- **Do not silently change defaults:** changing defaults can alter script results even when the command line stays identical.
- **Maintain time-boxed aliases:** when renaming a command, keep the old alias, announce the new name in help and documentation, and remove it at a published release milestone.
- **Version output schemas:** add fields backward-compatibly when possible; for breaking structural changes, introduce a new schema version or format version.
- **Publish exit codes:** do not reassign an existing error code to a different meaning.
- **Test sample scripts:** keep CLI invocation examples as part of your documentation or integration test suite to catch contract regressions.

When a breaking change is unavoidable, announce it in advance, document the migration path clearly, and give users time to update scripts. You can support old and new commands or schemas in parallel during a transition window.

## 10. Test the command contract

Tests should verify both the syntax and the exact data scripts receive. With Spring Shell, you can use `@ShellTest`, `ShellTestClient`, and `ShellAssertions` to issue commands and inspect output content.

A contract test suite should cover:

1. **Command name:** the primary name is registered; old aliases still work during their support window.
2. **Required options:** omitting `--sku` produces a recognizable usage error.
3. **Types and validation:** malformed codes or out-of-range `--limit` values are rejected.
4. **Default values:** invoking without `--format` yields the published default output.
5. **Plain output:** labels and field ordering match the human-facing output.
6. **JSON output:** parses with a JSON parser; field names, types, and `schemaVersion` match the contract.
7. **Exit codes:** success returns `0`; input and business errors return the documented non-zero codes in non-interactive mode.
8. **No stray output:** JSON payloads are not mixed with banners, prompts, or progress messages.

Example verifying JSON structure with Jackson:

~~~java
JsonNode json = objectMapper.readTree(output);

assertThat(json.path("schemaVersion").asInt()).isEqualTo(1);
assertThat(json.path("sku").asText()).isEqualTo("SKU-001");
assertThat(json.path("availableQuantity").isInt()).isTrue();
~~~

Do not rely solely on full JSON string comparison unless field order is an explicit guarantee of the schema. Parse the JSON and assert field names, types, and values. If field order matters for a specific protocol, document and test it explicitly.

## 11. Pre-release CLI checklist

Before publishing a command for script usage, verify:

- Command names are declared explicitly and do not depend on Java method names.
- Long option names, data types, default values, and validation rules are documented in help.
- Positional arguments are kept minimal and never reordered after release.
- Old aliases and deprecation policies are published whenever renaming.
- Plain/JSON formats are cleanly separated; JSON uses a dedicated DTO and schema version.
- Exit codes accurately reflect execution outcomes and stay stable for callers.
- Non-interactive mode never waits on prompts and never mixes payload data with progress messages.
- Tests cover syntax, output, errors, and exit codes.

## Conclusion

A command used in scripts should be designed as a public interface. Command names, options, data types, defaults, output formats, and exit codes all affect callers. Name commands clearly, prefer named options, provide machine-readable output with a controlled schema, map errors to stable exit codes, and preserve compatibility across changes. These practices help Spring Shell CLIs run reliably across terminals, scripts, and automation pipelines.

## References

- [Spring Shell 4.x – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.x – Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell 4.x – Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Spring Shell 4.x – Execution and Non-interactive Mode](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.x – Exception Handling and Exit Status](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.x API – Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
- [Spring Shell 4.x API – ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html)
- [Command Line Interface Guidelines](https://clig.dev/)
