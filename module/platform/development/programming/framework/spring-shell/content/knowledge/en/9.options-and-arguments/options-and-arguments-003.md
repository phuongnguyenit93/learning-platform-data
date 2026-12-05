# Required, Optional, and Default Values

When designing commands for Spring Shell, each parameter needs clear rules: whether the user must provide it, when it can be omitted, and what value the application uses if the parameter is absent. Spring Shell 4 supports these rules through `@Argument` and `@Option`. The examples and boolean syntax in this lesson follow the Spring Shell 4.0.4 documentation.

`@Argument` describes data by its position on the command line. `@Option` describes named data, typically written as `--name value` or `-n value`. The two parameter types have different ways of declaring whether they are required, so choose the right annotation before configuring default values.

## 1. Distinguishing Arguments and Options

A command can accept both arguments and options:

```text
deploy production --replicas 3 --region ap-southeast-1
```

In this example:

- `production` is a positional argument, identified by position.
- `--replicas 3` is a named option with name `replicas` and value `3`.
- `--region ap-southeast-1` is a named option with name `region`.

Corresponding declaration in Spring Shell 4:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    @Command(name = "deploy", description = "Deploy the application")
    public String deploy(
            @Argument(index = 0, description = "Deployment environment") String environment,
            @Option(longName = "replicas", required = true, description = "Number of replicas") Integer replicas,
            @Option(longName = "region", defaultValue = "ap-southeast-1", description = "Deployment region") String region) {
        return "Deploy " + environment + " with " + replicas + " replicas in " + region;
    }
}
```

Arguments are indexed starting from `0`. Options are recognized by their short or long name. Spring Shell allows placing options and arguments at different positions on the command line; the parser distinguishes them by syntax rather than relying solely on order of appearance.

## 2. Required Arguments and Arguments with Default Values

In the 4.x annotation API, `@Argument` has the attributes `index`, `description`, and `defaultValue`. This annotation **does not have a `required` attribute**.

If `defaultValue` is not declared, the positional argument must be provided when invoking the command. For example:

```java
@Command(name = "user show", description = "Show user information")
public String showUser(
        @Argument(index = 0, description = "User ID") String userId) {
    return "User ID: " + userId;
}
```

Valid command:

```text
user show 42
```

If you invoke `user show` without a user ID, Spring Shell has no value to bind to the required argument and will report an error before invoking the method.

### Making an Argument Optional

To allow the user to omit an argument, declare `defaultValue`:

```java
@Command(name = "greet", description = "Greet the user")
public String greet(
        @Argument(index = 0, description = "User name", defaultValue = "World") String name) {
    return "Hello " + name;
}
```

Both invocations are valid:

```text
greet
greet Alice
```

When the user invokes `greet`, the `name` parameter receives `World`. When invoking `greet Alice`, the directly supplied value replaces the default value.

There is no `@Argument(required = false)`. For positional arguments, `defaultValue` is the way to declare a fallback value used when the caller does not provide the corresponding token.

## 3. Required Options

In `@Option`, the `required` attribute determines whether the user must supply that option. The default value of `required` is `false`.

If an option is a condition for the command to operate, set `required = true`:

```java
@Command(name = "backup", description = "Create a backup")
public String backup(
        @Option(longName = "destination", required = true,
                description = "Directory to store the backup") String destination) {
    return "Backup destination: " + destination;
}
```

The command requires the `--destination` option:

```text
backup --destination ./backups
```

If the option is omitted:

```text
backup
```

Spring Shell reports a missing required option and does not invoke the `backup` method. This presence check happens at the command binding layer before business logic runs.

You can use both a short name and a long name for the same option:

```java
@Option(shortName = 'd', longName = "destination", required = true)
String destination
```

Then the user can write `-d ./backups` or `--destination ./backups`.

## 4. Optional Options

Because `required` defaults to `false`, an option can be omitted if this attribute is not declared:

```java
@Command(name = "report list", description = "List reports")
public String listReports(
        @Option(longName = "status", description = "Filter by status") String status) {
    if (status == null) {
        return "Listing all reports";
    }
    return "Listing reports with status " + status;
}
```

Two invocations:

```text
report list
report list --status READY
```

When an optional option without a default is omitted, reference-type parameters such as `String` can receive `null`; therefore, handle the absent case before using it. For numeric or boolean parameters that may be absent, consider wrapper types like `Integer` and `Boolean` to clearly represent the absence of a value. Primitive types like `int` and `boolean` cannot hold `null`.

### Options Without a Default Differ from Options with an Empty Value

The following two commands represent two different situations:

```text
report list
report list --status ""
```

The first command omits the `status` option. The second command passes the option, but its value is an empty string. If business logic needs to distinguish between these two cases, check the value after binding and clearly define how empty strings are handled.

## 5. Default Values for Options

When an option usually takes a common value in most cases, declare `defaultValue` so users do not have to re-enter it:

```java
@Command(name = "report export", description = "Export report")
public String exportReport(
        @Option(longName = "format", description = "File format", defaultValue = "csv") String format,
        @Option(longName = "output", description = "File path", defaultValue = "./report.csv") String output) {
    return "Export report as " + format + " to " + output;
}
```

The command can be called without specifying the options:

```text
report export
```

Spring Shell binds `format` to `csv` and `output` to `./report.csv`. Users can still override the defaults:

```text
report export --format json --output ./report.json
```

The value explicitly passed on the command line is used instead of the default value.

The `defaultValue` attribute on the annotation is of type `String`. If the method parameter is `Integer`, `Boolean`, an enum, or another type with a corresponding converter, Spring Shell converts the default string to the parameter type during binding. Therefore, the default value must be formatted compatibly with the data type.

Choose a clear policy for each option. `required = true` requires the user to pass the option; `defaultValue` is meaningful when the user omits the option. Avoid declaring both at the same time because one attribute demands presence while the other provides a value when absent.

## 6. Default Values for Arguments

`@Argument` also supports `defaultValue`. Usage is the same as with options: when the user does not provide the argument at that position, Spring Shell uses the default value.

```java
@Command(name = "server start", description = "Start the server")
public String startServer(
        @Argument(index = 0, description = "Profile", defaultValue = "local") String profile,
        @Argument(index = 1, description = "Port", defaultValue = "8080") Integer port) {
    return "Starting with profile=" + profile + ", port=" + port;
}
```

Examples:

```text
server start
```

Uses `profile=local` and `port=8080`.

```text
server start production 9090
```

Uses `profile=production` and `port=9090`.

For positional arguments, the index order must be preserved. If you want users to change only a value at a later position, consider using a named option to avoid having to pass earlier arguments again.

## 7. Required, Optional, and Default: Comparison Table

| Need | Declaration | When omitted by user |
|---|---|---|
| Required argument | `@Argument(index = 0)` | Missing argument, command is not invoked |
| Argument with default | `@Argument(index = 0, defaultValue = "local")` | Receives `local` |
| Required option | `@Option(longName = "project", required = true)` | Missing option, command is not invoked |
| Optional option | `@Option(longName = "verbose")` or `required = false` | No user-supplied value; handle absent case |
| Option with default | `@Option(longName = "format", defaultValue = "json")` | Receives `json` |

Remember that `required` only exists on `@Option`. `@Argument` uses `defaultValue` to allow omitting that position.

## 8. Boolean Options Can Act as Flags

In Spring Shell 4.0.4, options of type `boolean` or `Boolean` can be used as a flag without an accompanying value. When the user writes only the option name, Spring Shell sets the value to `true`:

```text
deploy --dry-run
```

If you want to pass it explicitly, you can use:

```text
deploy --dry-run=false
deploy --dry-run false
```

When the token immediately following a boolean option is `true` or `false` (case-insensitive), the parser takes that token as the boolean value. If the next token is any other word, the parser keeps it as an argument rather than treating it as a boolean value. Non-boolean options still require a value when present.

If you want `dry-run` off by default and enabled only when the user passes it, you can write:

```java
@Option(longName = "dry-run", defaultValue = "false") Boolean dryRun
```

When invoking `deploy`, `dryRun` is `false`. When invoking `deploy --dry-run`, the value is `true`; when invoking `deploy --dry-run false`, the value is `false`.

## 9. Choosing the Right Data Type for Optional Parameters

The Java type affects how the application handles cases where the parameter is absent:

| Parameter type | When appropriate | Notes |
|---|---|---|
| `String` | Optional text | Can check `null` and empty string separately |
| `Integer`, `Long`, `BigDecimal` | Number that may be absent | Wrappers allow representing `null` when no value is given |
| `int`, `long`, `double` | Value must always be present or has a default | Primitives cannot represent `null` |
| `Boolean` | True/false state that may be absent | Can distinguish omitted from true/false when no default is set |
| `boolean` | Value is always present or has an explicit default | Primitives cannot represent `null` |
| Enum | A predefined set of values | Input or default value must be convertible to the enum |

Example using `Boolean` to represent three states:

```java
@Command(name = "cache inspect", description = "Inspect cache")
public String inspectCache(
        @Option(longName = "enabled", description = "Filter by cache status") Boolean enabled) {
    if (enabled == null) {
        return "Not filtering by status";
    }
    return enabled ? "Enabled caches only" : "Disabled caches only";
}
```

With a wrapper type, the method can distinguish when the user omitted the option from when the user passed `true` or `false`. If `defaultValue` is set, the absent state is replaced by the default value and is no longer represented as `null`.

## 10. Default Values Do Not Replace Validation

`required` checks the presence of the option. `defaultValue` provides a value when the user omits the parameter. Neither automatically verifies that the data is valid according to business rules.

For example, `--replicas 0` is fully present yet invalid if the system requires at least one replica. You can combine Bean Validation to check value ranges:

```java
import jakarta.validation.constraints.Min;

@Command(name = "deploy", description = "Deploy the application")
public String deploy(
        @Option(longName = "replicas", required = true)
        @Min(1) Integer replicas) {
    return "Deploying " + replicas + " replicas";
}
```

When `--replicas` is missing, the `required` check detects that the option was not supplied. When `--replicas 0` is passed, the option is present but violates `@Min(1)`. These two errors have different causes and should be presented clearly to the user.

Similarly, if the default is `-1` while `@Min(1)` requires a value of at least `1`, the command will always fail whenever the user omits the option. Make sure default values also satisfy all validation constraints.

## 11. Designing User-Friendly Parameters

When deciding which parameters should be required, optional, or have defaults, base the decision on business semantics:

- **Required** when the command cannot execute properly without the data, such as the ID of the user to view or the destination directory when exporting data.
- **Optional** when a valid action can be performed without the parameter, such as a status filter or search keyword.
- **Defaulted** when the application has a sensible, safe, and intuitive choice for most invocations, such as CSV format or a default retry count.

Do not set a default just to avoid missing-data errors if that value could lead to the wrong action. For instance, avoid automatically picking an account or a production environment when the caller has not specified a target. For high-impact operations, requiring the target explicitly or asking for explicit confirmation is clearer.

Prefer named options when a command has many parameters or values whose order is easy to mix up. Use positional arguments for a few core values with a stable, readable order.

## 12. Practice Exercise

Build a `report generate` command for a reporting system. The command should accept:

- Report ID: required.
- Format: optional, defaults to `csv`.
- Maximum rows: optional, defaults to `100`.
- Preview only: optional, defaults to `false`.
- Output directory: required.

Carry out the following steps:

1. Declare the report ID with `@Argument(index = 0)` and no default.
2. Declare `format` with `@Option(defaultValue = "csv")`.
3. Declare `limit` with `@Option(defaultValue = "100") Integer`.
4. Declare `preview` with `@Option(defaultValue = "false") Boolean`.
5. Declare `output` with `@Option(required = true)`.
6. Run the command with all parameters and with optional options omitted to observe the defaults.
7. Omit the report ID or `output` to observe missing required parameter errors.
8. Pass `--limit 0` and add `@Min(1)` to distinguish validation errors from missing-option errors.
9. Record the values received by the method in each case.

**Deliverables:** command source code, a parameter table showing required/optional/default rules, test commands, and corresponding output.

## 13. Pre-Release Command Checklist

- [ ] Positional arguments are separated from named options.
- [ ] Required arguments have an index and no unnecessary defaults.
- [ ] Skippable arguments declare `defaultValue`.
- [ ] Required options use `required = true`.
- [ ] Optional options handle the omitted case cleanly.
- [ ] Default values match the Java type and business rules.
- [ ] Wrapper types are considered when distinguishing absent values from `false` or `0`.
- [ ] Presence rules are checked: booleans can act as flags, other options require values.
- [ ] Tested both omitting and overriding default values.
- [ ] Defaults also satisfy validation constraints.
- [ ] Error messages clearly tell users which parameter is missing or invalid.

## References

- [Spring Shell Reference Documentation — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell API — `@Argument`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html)
- [Spring Shell API — `@Option`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
