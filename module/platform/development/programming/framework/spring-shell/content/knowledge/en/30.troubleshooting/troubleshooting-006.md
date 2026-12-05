# Booleans Parsed Differently from Older Version Behavior

After upgrading Spring Shell, a Boolean option may produce different results than in the older application: the flag fails to turn on, `false` values are ignored, the next token is misinterpreted as a Boolean value, or the command reports a missing option. The root cause usually lies in the parser version, parameter declarations, and the syntax entered by the user.

Spring Shell 3.3.x and 4.x do not share the same command model. The 3.3.x line provides legacy `@ShellMethod`/`@ShellOption` along with option arity. The 4.x line uses `@Command`, `@Option`, and `@Argument`; the new parser has its own rules for valueless Boolean flags. Beyond design differences, versions 4.0.0 and 4.0.1 also contained Boolean parser bugs that were fixed in 4.0.2.

This lesson belongs to the **Troubleshooting** chapter. It helps isolate issues by version, distinguish `boolean` from `Boolean`, inspect defaults and arity, understand how the 4.0.4 parser consumes `true`/`false` tokens, and reproduce behavior with `ShellTestClient` before changing commands or scripts.

After completing this lesson, you will be able to:

- Identify the exact Spring Shell version resolved in your application.
- Distinguish Boolean behavior between legacy 3.3.x annotations and the 4.x parser.
- Check primitive `boolean`, wrapper `Boolean`, `defaultValue`, and arity.
- Predict how the parser handles bare flags, explicit `true`/`false`, and trailing arguments.
- Recognize the 4.0.0 and 4.0.1 Boolean bugs fixed in 4.0.2.
- Write tests covering commands with subcommands, positional arguments, and Boolean options.
- Choose a stable fix without breaking the semantics of existing scripts.

## Common Symptoms

| Symptom | Observable Behavior |
| --- | --- |
| Flag does not turn on | Invoking `deploy release staging --dry-run` passes `false` to the method. |
| `false` value is ignored | `--dry-run false` produces `true` or reports an extra argument. |
| Token after flag is lost | `--dry-run staging` causes the command to miss the `staging` argument. |
| Command reports missing value | `--dry-run` is treated as an option requiring a value. |
| Fails only with subcommands | `deploy release --dry-run` behaves differently from a flat `deploy` command. |
| Tests and packaged JAR differ | Tests resolve a different dependency version or command registration than the deployed artifact. |
| Only one declaration style fails | Legacy annotations, the new annotation model, or programmatic registration bind differently. |

Do not immediately change every `boolean` to `Boolean` or blindly add `defaultValue`. First determine which parser is running and which API registered the command.

## Identify the Actual Parser Version

Boolean bugs are directly tied to early Spring Shell 4.x releases. Inspect the resolved dependencies rather than reading only `pom.xml` or `build.gradle`, because dependency management can override versions.

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency spring-shell-core --configuration runtimeClasspath
```

Check the following:

- Which version of `spring-shell-core` is resolved.
- Whether multiple Spring Shell modules resolve to mismatched versions.
- Whether test runtime and application runtime use the same version.
- Whether a custom `CommandParser` is registered in the Spring context.
- Whether the command uses legacy annotations or the new annotation model.

If the actual resolved dependency is still 4.0.0 or 4.0.1, do not infer behavior from 4.0.4 documentation. Those bugs were resolved in patch releases.

## Distinguish 3.3.x and 4.x Behavior

### Spring Shell 3.3.x

In 3.3.x, Booleans are commonly used as flags. With legacy `@ShellOption`, default arity is inferred from the parameter type: Boolean types default to arity `0`, while other types normally take one token. The 3.3.4 documentation illustrates these cases:

| Legacy Declaration | When Option Is Omitted | When Flag Is Passed | When Explicit `false` Is Passed |
| --- | --- | --- | --- |
| `boolean` without default | `false` | `true` | Can receive `false` depending on binding configuration. |
| `boolean` with default `true` | `true` | Depends on arity/default configuration | Test the command's actual syntax. |
| `boolean` with default `false` | `false` | Depends on arity/default configuration | Test the command's actual syntax. |
| `Boolean` without default | Can represent `null` when absent | `true` | `false` |

One detail to watch when switching command registration styles: annotation examples in the 3.3.4 docs show an omitted `Boolean` as `false`, whereas programmatic `CommandRegistration` examples show `null`. Therefore, do not infer absence state from the wrapper type alone; verify the binding path your application actually uses and set explicit defaults when deterministic behavior is needed.

Legacy annotation example:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class LegacyDeployCommands {

    @ShellMethod(key = "deploy release")
    String release(
            @ShellOption(value = "environment") String environment,
            @ShellOption(value = "dry-run") boolean dryRun) {
        return "environment=" + environment + ", dryRun=" + dryRun;
    }
}
```

Corresponding syntax:

```text
deploy release --environment staging
deploy release --environment staging --dry-run
deploy release --environment staging --dry-run false
```

With legacy annotations, `@ShellOption` can declare `arity` explicitly. If `arity` was manually set on a Boolean option, review it carefully because it can alter how many tokens the option consumes compared to the default heuristic.

### Spring Shell 4.0.4

In 4.0.x, commands use `@Command`, options use `@Option`, and positional arguments use `@Argument`. The 4.0.4 parser specifies:

- `boolean` and `Boolean` can appear as valueless flags; `--verbose` sets the value to `true`.
- Explicit values are supported via `--verbose=true`, `--verbose=false`, `--verbose true`, or `--verbose false`.
- With space-separated syntax, the following token is consumed as the Boolean value only if it is `true` or `false` (case-insensitive).
- If the following token is neither `true` nor `false`, it remains a positional argument.
- Non-Boolean options still require a value.

Examples:

```text
deploy release staging --dry-run
deploy release --dry-run staging
deploy release --dry-run=true staging
deploy release --dry-run false staging
deploy release --dry-run=false staging
```

For a command with an `environment` argument, these commands yield:

| Input | `environment` | `dryRun` |
| --- | --- | --- |
| `deploy release staging` | `staging` | `false` if default is `false` |
| `deploy release staging --dry-run` | `staging` | `true` |
| `deploy release --dry-run staging` | `staging` | `true` |
| `deploy release --dry-run=true staging` | `staging` | `true` |
| `deploy release --dry-run false staging` | `staging` | `false` |
| `deploy release --dry-run=false staging` | `staging` | `false` |

The key rule is that the `staging` token is not consumed as a Boolean value because it is neither `true` nor `false`. Thus, if `staging` disappears from arguments in your application, check the parser version, custom parsers, or parameter declarations before rearranging command syntax.

Example 4.0.4 command with explicit default:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeployCommands {

    @Command(name = "deploy release")
    String release(
            @Argument(index = 0, description = "Deployment environment") String environment,
            @Option(longName = "dry-run", defaultValue = "false") boolean dryRun) {
        return "environment=" + environment + ", dryRun=" + dryRun;
    }
}
```

An explicit default makes behavior predictable when the option is omitted. If business logic must distinguish three states—omitted, `true`, and `false`—use `Boolean` and write tests for the omitted state instead of assuming wrappers share the same default across every registration mode.

## Boolean Bugs Fixed Across 4.0.x Releases

Not every discrepancy is an application configuration mistake. Release notes record specific issues:

| Version | Change or Bug | Impact |
| --- | --- | --- |
| 4.0.0 | Primitive options could fail when no explicit value was passed (`#1262`). | Bare Boolean flags did not work reliably as expected. |
| 4.0.1 | Parser improved to accept Boolean options without values (`#1304`). | Bare flag behavior improved, but bugs remained with arguments or subcommands. |
| 4.0.2 | Fixed valueless Boolean flags in subcommands (`#1331`) and valueless Boolean options when a command has arguments (`#1309`). | Key milestone fixing two common migration issues. |
| 4.0.3 | Continued parser/completion fixes; no new bare Boolean changes noted in release notes. | Review full release notes when upgrading patches. |
| 4.0.4 | Fixed escaped quotes handling in `DefaultCommandParser` (`#1374`). | Can affect quoted scripts; not primarily a Boolean flag fix. |

If the application is on 4.0.0 or 4.0.1 and encounters Boolean flag issues, upgrade to a patched release before writing workarounds. For applications on 4.0.2 or later, reproduce against the default parser and check command declarations, dependency versions, default values, or custom parsers.

## Diagnosing by Root Cause

### 1. Bare Flag Returns false

Check in order:

1. Confirm the parameter type is actually `boolean` or `Boolean`, not `String`/`Object`.
2. Confirm the option name matches input syntax, e.g., `longName = "dry-run"` matches `--dry-run`.
3. Confirm no unexpected default value overrides behavior.
4. Confirm the minimum version containing Boolean parser fixes for commands with arguments/subcommands.
5. Check whether any custom `CommandParser`, converter, or wrapper alters tokens before binding.

On 4.0.4, test both `--dry-run` and `--dry-run=true`. If explicit true works while the bare flag fails, recheck the runtime version and injected parser.

### 2. false Value Interpreted as true

Test two equivalent forms:

```text
deploy release staging --dry-run=false
deploy release --dry-run false staging
```

If only the `=` form works, inspect tokenization, quoting, custom parsers, and the script runner. If both yield `true`, check whether the command method inverts logic, assigns a default after binding, or whether tests invoke a different command bean.

Do not use `--no-dry-run`, `--dry-run=0`, `--dry-run=no`, or arbitrary strings unless the application defines a custom parser or converter for those forms. Spring Shell 4.0.4's default syntax specifies Boolean values as `true` or `false`.

### 3. Argument After Boolean Is Lost

In 4.0.4, the next token becomes the Boolean value only if it is `true` or `false`. Example:

```text
deploy release --dry-run staging
```

`staging` must remain an argument. If it gets consumed, check:

- Is the application running 4.0.0/4.0.1?
- Is `--dry-run` actually recognized as a Boolean option?
- Was the parameter mistakenly declared as `String` or a custom type?
- Is `@Argument(index = 0)` placed properly on the environment parameter?
- Does a custom parser use older token-consumption rules?

### 4. Fails Only with Subcommands

Reproduce using a minimal command with a subcommand, one Boolean option, and one argument. Spring Shell 4.0.2 fixed valueless Boolean flags specifically in subcommands. If the command succeeds without a subcommand but fails with one on 4.0.0/4.0.1, test on 4.0.2+ before changing annotations.

### 5. Wrapper Boolean Has Unexpected Absent State

`Boolean` can represent `null`, whereas primitive `boolean` only has `true`/`false`. However, the absent value also depends on defaults and registration style. For stable binary behavior, declare explicitly:

```java
@Option(longName = "dry-run", defaultValue = "false") boolean dryRun
```

If `null` means "user did not specify", use `Boolean`, omit arbitrary defaults, and write a test verifying the absent value. Avoid replacing the wrapper with a primitive when business logic must distinguish "omitted" from "false".

### 6. Value Modified After Parsing

If parser tests pass yet the command returns a different result, inspect the rest of the pipeline:

- Custom converters for `Boolean` or wrapper types.
- Overloaded methods or command aliases pointing to another method.
- Defaults assigned in the service layer or configuration binding.
- Command method inverting logic such as `!dryRun` or using the wrong condition.
- Test context and packaged JAR resolving different dependencies or profiles.

Log the received value at the command boundary in a test environment to determine whether the change happens before or after binding. Do not log secrets or sensitive data when enabling debug logging in production.

## Reproducing with ShellTestClient

Testing via `ShellTestClient` verifies that the parser, command registry, and parameter binding work together. The example below targets Spring Shell 4.0.4.

Add `spring-shell-starter-test` to test dependencies according to the documentation for your Spring Shell line. This dependency provides `@ShellTest`, `ShellTestClient`, and shell screen assertions.

Test application:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@SpringBootApplication
class BooleanTestApplication {

    @Command(name = "deploy release")
    String release(
            @Argument(index = 0) String environment,
            @Option(longName = "dry-run", defaultValue = "false") boolean dryRun) {
        return "environment=" + environment + ", dryRun=" + dryRun;
    }
}
```

Tests:

```java
import static org.springframework.shell.test.ShellAssertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest
@ContextConfiguration(classes = BooleanTestApplication.class)
class BooleanOptionTests {

    @Autowired
    ShellTestClient client;

    @Test
    void missingFlagUsesFalseDefault() throws Exception {
        ShellScreen screen = client.sendCommand("deploy release staging");
        assertThat(screen).containsText("environment=staging, dryRun=false");
    }

    @Test
    void bareFlagEnablesDryRun() throws Exception {
        ShellScreen screen = client.sendCommand("deploy release staging --dry-run");
        assertThat(screen).containsText("environment=staging, dryRun=true");
    }

    @Test
    void bareFlagBeforeArgumentKeepsArgument() throws Exception {
        ShellScreen screen = client.sendCommand("deploy release --dry-run staging");
        assertThat(screen).containsText("environment=staging, dryRun=true");
    }

    @Test
    void explicitFalseWithEqualsIsFalse() throws Exception {
        ShellScreen screen = client.sendCommand("deploy release --dry-run=false staging");
        assertThat(screen).containsText("environment=staging, dryRun=false");
    }

    @Test
    void explicitFalseWithSpaceIsFalse() throws Exception {
        ShellScreen screen = client.sendCommand("deploy release --dry-run false staging");
        assertThat(screen).containsText("environment=staging, dryRun=false");
    }
}
```

If this test fails on 4.0.0/4.0.1 yet passes on 4.0.2+, compare results with the release notes. If it still fails on 4.0.4, inspect custom parsers, command declarations, and dependency versions before writing workarounds.

## Testing Legacy 3.3.x Commands

While the application remains on 3.3.x, keep tests for both primitive and wrapper types if code uses both:

```java
@ShellComponent
class LegacyBooleanCommands {

    @ShellMethod(key = "legacy flags")
    String flags(
            @ShellOption(value = "enabled") boolean enabled,
            @ShellOption(value = "optional") Boolean optional) {
        return "enabled=" + enabled + ", optional=" + optional;
    }
}
```

Input matrix to test against the application's actual binding style:

```text
legacy flags
legacy flags --enabled
legacy flags --optional
legacy flags --optional false
```

If using programmatic `CommandRegistration`, write dedicated tests for that registration path; do not extrapolate from annotation tests. The 3.3.4 docs show that `Boolean` can be `null` when absent in programmatic registration.

## Resolution Workflow

1. **Capture the failing input:** save the exact command string, including Boolean flag position, arguments, and subcommands.
2. **Determine runtime version:** inspect the dependency trees for both runtime and test scopes.
3. **Identify binding model:** legacy annotations, new annotations, or programmatic registration.
4. **Inspect method signature:** `boolean`/`Boolean` types, `@Option`/`@Argument`, option names, defaults, and arity.
5. **Create a minimal command:** one Boolean option and one argument to isolate the parser from business logic.
6. **Run the test matrix:** omitted option, bare flag, explicit true, explicit false, other trailing token, and subcommands.
7. **Check release notes:** upgrade past fixed patches if running an affected release.
8. **Review legacy scripts:** update syntax or quoting if scripts relied on older parser token consumption.
9. **Verify the packaged artifact:** run the same command on the actual JAR to ensure runtime dependencies match tests.
10. **Add a custom parser only for compatibility requirements:** maintain test coverage for all custom syntax.

## Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Bare flag fails on 4.0.0 | Primitive option bug without explicit value (`#1262`). | Upgrade patch version and retest. |
| Bare flag fails with argument on 4.0.1 | Parser partially improved but `#1309` still present. | Use 4.0.2+ and verify with a minimal command. |
| Bare flag fails in subcommand on 4.0.1 | Bug `#1331` not yet fixed. | Use 4.0.2+ and add subcommand tests. |
| `--flag false` does not become false | Older parser, non-Boolean option, or custom parser consuming token differently. | Verify type/version; test `--flag=false` and `--flag false`. |
| Argument after flag is lost | Older parser or token treated as value of a non-Boolean option. | Check `@Option` declaration and version; in 4.0.4 non-true/false tokens must remain arguments. |
| Cannot distinguish omitted from false | Using primitive when three-state tracking is needed or unclear default. | Use `Boolean` and test null, or set an explicit default. |
| `--flag` reports missing value | Option not recognized as Boolean. | Check parameter type and `longName`/`shortName`. |
| Tests pass but JAR fails | Runtime dependencies differ from test runtime or JAR uses another profile. | Check dependency tree and run process smoke tests. |
| Only commands with custom parser fail | Custom parser does not preserve current Boolean rules. | Update parser and test full tokenization. |
| `--flag=0` not treated as false | Default parser expects `true`/`false` literals. | Use `--flag=false` or define an intentional converter/parser. |

## Post-Fix Verification Checklist

- [ ] Verified actual Spring Shell version at runtime.
- [ ] Tests and packaged application use the same version.
- [ ] Confirmed whether the command uses legacy annotations, new annotations, or programmatic registration.
- [ ] Checked `boolean` or `Boolean` type and default value.
- [ ] Checked `@ShellOption` arity if still on 3.3.x.
- [ ] Avoided configuring arity on 4.x `@Option`.
- [ ] Bare flag produces `true` on 4.0.4.
- [ ] `--flag=true` and `--flag=false` produce expected values.
- [ ] Space-separated `--flag false` form tested.
- [ ] Token other than `true`/`false` after a bare flag remains a positional argument on 4.0.4.
- [ ] Commands with subcommands tested.
- [ ] Wrapper `Boolean` has dedicated tests for the omitted state if `null` is meaningful.
- [ ] Legacy scripts and quoting checked.
- [ ] Custom parser/converter has dedicated tests for Boolean rules if used.
- [ ] Packaged JAR or executable smoke-tested with the originally failing command.

## Key Takeaways

Boolean behavior differs between Spring Shell 3.3.x and 4.x, and also depends on command registration style, parameter type, and defaults. In 3.3.x, legacy `@ShellOption` defaults to arity `0` for Booleans; docs show both bare flags and explicit false are supported. In 4.0.4, `--flag` sets Booleans to true; the following token is consumed only if it is `true` or `false`, while any other token stays an argument. Spring Shell 4.0.0 and 4.0.1 contained Boolean bugs fixed in 4.0.2. When troubleshooting, verify runtime version, binding model, and parameter signatures, and reproduce with `ShellTestClient` before altering commands or scripts.

## References

- [Spring Shell 3.3.4 — Types](https://docs.spring.io/spring-shell/reference/3.3/options/types.html): Boolean primitive/wrapper types, default values, and annotation/programmatic registration examples.
- [Spring Shell 3.3.4 — Options](https://docs.spring.io/spring-shell/reference/3.3/options/): distinguishing options and positional parameters in the 3.3.x line.
- [Spring Shell 3.3.0 API — `ShellOption`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellOption.html): `arity`, `defaultValue`, `NULL`, `NONE`, and default arity heuristics for Booleans.
- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): Boolean bare flag rules, explicit values, next-token rules, arguments, and quoting.
- [Spring Shell 4.0.4 API — `Option`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): option types, `defaultValue`, `required`, `shortName`, and `longName`.
- [Spring Shell 4.0.4 — Testing](https://docs.spring.io/spring-shell/reference/testing.html): `@ShellTest`, `ShellTestClient`, `ShellScreen`, and command assertions.
- [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases): Boolean bugs in 4.0.0/4.0.1, fixes in 4.0.2, and subsequent parser changes.
- [Spring Shell 4.0.1 release notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.1): bare Boolean option improvements and remaining issues in that release.
- [Spring Shell 4.0.2 release notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.2): fixes for valueless Boolean flags in subcommands and commands with arguments.
