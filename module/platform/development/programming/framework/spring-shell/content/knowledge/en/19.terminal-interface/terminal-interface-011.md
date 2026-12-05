# Plain Text Mode When Output Is Redirected

When running a command in a terminal, colors, decorative Unicode symbols, and cursor effects can make results easier to read. However, when output is redirected to a file, a pipe, or a CI system, those effects can turn into unwanted noise. ANSI codes may appear verbatim in files, spinner characters corrupt log content, and interactive prompts can cause automated tasks to hang indefinitely.

Spring Shell provides the `dump` theme to produce less decorated output. Combining this theme with non-interactive mode and a stable output contract allows an application to serve both terminal users and automated scripts.

This lesson uses Spring Shell 4.0.4.

## 1. Why Is Plain Text Mode Needed?

A modern terminal can interpret control sequences such as ANSI escape sequences to change colors, apply bold, move the cursor, or clear the screen. When output goes to a terminal, control sequences are interpreted. When output goes to a file or pipe, the receiving program sees those raw control bytes directly.

For example, a colored string may contain ESC characters and color codes:

```text
\u001B[31mERROR\u001B[0m: Cannot connect
```

In an ANSI-capable terminal, the word `ERROR` renders in red. In a text file, the control sequence can appear as garbled characters or make log-processing tools difficult to parse.

Common problems when redirecting output:

- ANSI color codes end up inside result files.
- Decorative symbols or emoji are unsupported by the font or consumer.
- Spinners using backspace or carriage return cause multi-line logs to overwrite or become hard to parse.
- Screen clearing, cursor movement, and single-line updates are unsuitable for sequential files.
- Interactive prompts wait for input inside pipelines or CI where no human is typing.
- Application logs mix into stdout, breaking JSON or CSV that scripts need to parse.

Plain text mode makes results easy to save, diff, search, and pass to other tools.

## 2. Distinguishing Terminal, TTY/PTY, and Redirection

TTY is a terminal device; PTY is a pseudo-terminal, commonly allocated by terminal emulators, SSH, or CI tools to emulate a terminal. A program can inspect terminal capabilities to decide whether to enable interactivity or visual effects.

Several scenarios:

| Execution Method | Characteristics | Considerations |
|---|---|---|
| Run directly in a terminal | Input and output are typically attached to a terminal | Can use prompts, colors, and effects if supported by the terminal |
| Redirect stdout to a file | `stdout` goes to a file; stdin may still be a terminal | Output must be clean; prompts could be written into the file |
| Pipe stdout to another program | Output becomes the next program's input | Do not mix extraneous messages into the payload |
| Run in CI without a real terminal | Usually no PTY or interactive input | Avoid prompts, spinners, and full-screen UI |
| Redirect stderr only | Result data still goes to the terminal or stdout | Logs and output are separated according to OS redirection |

Output redirection and non-interactive mode are two different concepts. For instance, `stdout` can be redirected to a file while `stdin` remains connected to a terminal. Redirecting one stream does not automatically prove the application should switch to non-interactive mode.

## 3. Selecting Spring Shell's `dump` Theme

Spring Shell has two built-in themes described in the documentation:

- `default`: the default theme, supporting styling and decorative figures.
- `dump`: disables color styling and avoids special figures.

Select a theme via the `spring.shell.theme.name` property.

In `application.yml`:

```yaml
spring:
  shell:
    theme:
      name: dump
```

Or pass it directly when running the JAR:

```bash
java -jar target/admin-cli.jar \
  --spring.shell.theme.name=dump
```

The `dump` theme is suitable when you want output from components using Spring Shell theming to be readable in files or pipes. It affects styles and figures resolved through the theme. It does not automatically strip ANSI sequences written manually by application code, nor does it convert all Unicode content produced by commands into ASCII.

Therefore, if a command manually concatenates `\u001B[31m` or prints emoji directly, the application must adjust that output code. Do not treat `dump` as a universal filter that sanitizes every byte on stdout.

## 4. Running Commands Non-Interactively When Redirecting

In Spring Shell 4, interactive mode is enabled by default, even when the process is launched with command-line arguments. To execute a command passed via arguments and then exit, set `spring.shell.interactive.enabled=false`. Spring Shell then uses `NonInteractiveShellRunner`.

Example of running a command and saving the output:

```bash
java -jar target/admin-cli.jar \
  --spring.shell.interactive.enabled=false \
  --spring.shell.theme.name=dump \
  report list --status ACTIVE \
  > reports.txt
```

If you want to separate diagnostic logs from result data:

```bash
java -jar target/admin-cli.jar \
  --spring.shell.interactive.enabled=false \
  --spring.shell.theme.name=dump \
  report list --status ACTIVE \
  > reports.txt 2> diagnostics.log
```

In this example, `reports.txt` is redirected stdout and `diagnostics.log` is redirected stderr. Actual stream routing also depends on your logging backend and how the application writes output. Configure a separate logger if Spring Boot or library logs still go to the console.

In PowerShell, you can run similarly:

```powershell
java -jar .\target\admin-cli.jar `
  --spring.shell.interactive.enabled=false `
  --spring.shell.theme.name=dump `
  report list --status ACTIVE `
  > .\reports.txt 2> .\diagnostics.log
```

If an interactive session is still needed, only select the `dump` theme to reduce styling; do not set `interactive.enabled=false` since that property changes the runner and how the application accepts commands.

## 5. Using a Dedicated Profile for Automation

An application can use the `default` theme when humans interact directly and the `dump` theme when running batch jobs. Separating configuration with Spring profiles avoids repeatedly passing multiple properties.

`application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    theme:
      name: default
```

`application-batch.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    theme:
      name: dump
```

Launching with the batch profile:

```bash
java -jar target/admin-cli.jar \
  --spring.profiles.active=batch \
  report export --format csv --output ./reports/daily.csv \
  > command-output.txt 2> command-diagnostics.log
```

The `batch` profile selects the non-interactive runner and the minimally decorated theme. You can add dedicated logging configuration to this profile to keep stdout reserved for command data and send logs to a file or log aggregation system.

## 6. Keeping stdout Strictly for Command Data

When output is read by another program, stdout should follow a stable contract. If a command outputs JSON, stdout should contain only JSON. If it outputs CSV, stdout should contain only the header and data rows conforming to the published schema.

Example of a command exporting CSV:

```java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class UserExportCommands {

    @Command(name = "user export", description = "Export user list")
    public void export(CommandContext context) {
        var writer = context.outputWriter();
        writer.println("id,name,status");
        writer.println("U-1001,An,ACTIVE");
        writer.println("U-1002,Binh,ACTIVE");
        writer.flush();
    }
}
```

`CommandContext.outputWriter()` is Spring Shell's recommended way for commands to write to the shell. There is no need to call `System.out.println()` directly in commands. When running non-interactively and redirecting stdout, verify that the writer is wired to the output stream used by the runner in your application.

Avoid printing extra lines such as:

```text
Starting export...
Export completed successfully.
```

to the same stdout if the consuming program expects CSV. Move progress and status notices to a logger or a separate text output option.

## 7. Separating Logging from Payloads

Logs are for diagnostics; payloads are for users or consuming programs. If both write to stdout, a single log line can corrupt JSON/CSV.

Example Spring Boot configuration writing logs to a file:

```yaml
logging:
  file:
    name: logs/admin-cli.log
  level:
    root: INFO
    com.example.admin: DEBUG
```

Configuring a log file does not automatically guarantee every logger stops writing to the console across all logging backends. Check the active appender/pattern configuration and explicitly decide whether logs may appear on stderr or must go to a file or centralized logging system.

In Java code, use SLF4J for diagnostics:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class ImportService {

    private static final Logger log =
            LoggerFactory.getLogger(ImportService.class);

    public void importFile(String fileName, int rowCount) {
        log.info("Imported file={}, rows={}", fileName, rowCount);
    }
}
```

Do not log tokens, passwords, or unnecessary personal data. If stderr is redirected to a diagnostics file, make sure error messages and logs contain no secrets.

## 8. Avoiding Spinners, Progress Animations, and Cursor Control

Spinners typically update the same position using carriage returns or backspaces. This effect is easy to follow in a terminal yet hard to read when saved to a file. Some terminal UI components also move the cursor, clear the screen, or redraw the entire display region.

When output lacks a real terminal:

- Avoid continuously running spinners.
- Do not use backspace characters to overwrite previous content.
- Do not clear the screen or move the cursor.
- Do not assume the terminal has a fixed width.
- Use independent progress lines if operators need to monitor progress.
- For automation, prefer reporting the final outcome or structured events.

Example of progress output suited for log files:

```text
10:00:01 STEP 1/3 validate - completed
10:00:02 STEP 2/3 export - started
10:00:05 STEP 2/3 export - completed rows=250
10:00:05 STEP 3/3 upload - completed
```

Each line is an independent event that can be searched or processed by other tools. There is no need to overwrite the same line with escape sequences.

## 9. Distinguishing Plain Text from ASCII

Plain text is not synonymous with ASCII. The `dump` theme omits color styling and avoids special figures, yet command content may still contain Unicode.

For example:

```text
Report exported successfully.
Owner: Nguyễn An
```

This is valid plain text as long as the file is written and read in UTF-8. There is no need to strip Vietnamese diacritics merely because output is redirected.

Only convert to ASCII when the receiving system explicitly requires it, such as a legacy protocol that only accepts ASCII. If needed, normalize at the export layer and clearly document the character substitution rules. Do not automatically strip Vietnamese accents from ordinary output.

Similarly, `dump` does not guarantee that every table or custom output contains only ASCII characters. If downstream consumers require schema-compliant CSV or JSON, generate that exact format rather than relying on terminal display appearance.

## 10. Handling Output from Tables and Terminal Components

Spring Shell can render ASCII tables and terminal UI components. When used in an interactive shell, borders and column padding make output easier for humans to read. When redirected, terminal width is no longer a reliable baseline and border characters can be difficult to parse.

For data intended for further processing:

- Provide CSV or JSON output with a clear schema.
- Use stable headers and fixed column ordering.
- Escape commas, quotes, and newlines per CSV standards when needed.
- Do not rely on whitespace to separate columns.
- Avoid putting colors or border characters into the payload.

For human-only output, you can keep a text table, though using a simple delimiter and one record per line is preferable. If both experiences are needed, offer `--format table` for terminals and `--format csv` or `--format json` for automation.

## 11. Do Not Assume Spring Shell Automatically Switches to Plain Text

There are several independent decisions:

| Decision | Configuration or Mechanism | Effect |
|---|---|---|
| Choose minimally decorated theme | `spring.shell.theme.name=dump` | Disables theme color styling and restricts special figures |
| Run commands from process arguments | `spring.shell.interactive.enabled=false` | Selects `NonInteractiveShellRunner` |
| Write command results | `CommandContext.outputWriter()` | Writes output through the command's writer |
| Write diagnostic information | SLF4J and logging backend | Routes logs to files, stderr, or logging systems |
| Produce machine-readable data | JSON/CSV or published format | Keeps output contract stable |

Do not assume redirecting stdout automatically changes the theme, disables the prompt, turns off logs, or strips manually emitted ANSI sequences. Spring Shell documentation describes the `dump` theme as a configuration choice; set it explicitly in automation configuration and inspect the actual output.

If your application uses JLine and needs custom logic based on terminal capabilities, rely on the terminal/capability API of the JLine version managed by Spring Shell. Do not create a separate standalone terminal just to check for a TTY, as it may reopen or interfere with streams already used by the shell. For applications that do not require auto-detection, explicit profiles or configuration flags are usually easier to test.

## 12. Inspecting Output Files

Verify results using the exact tool that will read the file in the pipeline.

Bash example:

```bash
java -jar target/admin-cli.jar \
  --spring.shell.interactive.enabled=false \
  --spring.shell.theme.name=dump \
  user export \
  > users.csv 2> diagnostics.log

head -n 5 users.csv
cat diagnostics.log
```

Check for ANSI codes in a file by searching for ESC bytes or `ESC [` sequences using your OS tools. In PowerShell, you can inspect the leading bytes of a file with:

```powershell
Format-Hex .\users.csv | Select-Object -First 10
```

If the output is JSON, use a JSON parser to verify the entire file is valid. If the output is CSV, use a CSV parser to check headers, column counts, and quoting rules. Do not merely open the file in an editor and inspect it visually.

## 13. Redirection Testing Matrix

Run the same command across multiple environments:

| Environment | Configuration | What to Verify |
|---|---|---|
| Interactive terminal | `default` theme, interactive enabled | Prompt, colors, and content display properly |
| Interactive terminal, dump theme | `spring.shell.theme.name=dump` | Content is readable without theme color styling |
| Redirected stdout | `dump` theme, non-interactive command | File contains only the expected payload |
| Redirected stdout and stderr | Two separate streams | Diagnostic logs do not corrupt the payload |
| Piped to parser | JSON/CSV output | Parser succeeds with no extra lines |
| CI without PTY | Non-interactive, dump theme | Does not wait for prompt, no terminal effects |

Checks to perform:

1. No prompt is written into the output file.
2. No color codes or cursor control sequences outside the contract.
3. No spinners or carriage returns overwriting lines.
4. Logs do not interleave into JSON/CSV.
5. File encoding matches consumer expectations.
6. Process exit code reflects command outcome per application convention.
7. Errors still produce sufficiently helpful messages in diagnostics.

## 14. Hands-On Exercise

Build a `user export --format <csv|json>` command to export user data. The command must work in both an interactive terminal and in CI when stdout is redirected.

Perform the following steps:

1. Configure the `default` theme for the interactive profile.
2. Create a `batch` profile using `spring.shell.theme.name=dump` and `spring.shell.interactive.enabled=false`.
3. Use `CommandContext.outputWriter()` to write command data.
4. Route diagnostic logs to a separate file or stream.
5. Do not use ANSI escapes, spinners, or cursor movement in payloads.
6. Export CSV with a fixed header and properly quoted data.
7. Export JSON with a stable schema.
8. Run the JAR with stdout redirected to one file and stderr redirected to another.
9. Use CSV/JSON parsers to validate the output files.
10. Verify the files contain no ANSI codes or out-of-contract log lines.
11. Run in CI or a non-PTY environment and confirm the process does not wait for input.

**Deliverables:** configuration for both profiles, command source, sample CSV/JSON files, diagnostics log, and redirection test results table.

## 15. Checklist Before Releasing a CLI

- [ ] Identified that output may be consumed by terminals, files, pipes, or CI.
- [ ] Selected the `dump` theme when minimally styled output without decorative figures is needed.
- [ ] Disabled interactive mode when running automated commands from process arguments.
- [ ] Avoided assuming stdout redirection automatically disables prompts or colors.
- [ ] Commands use `CommandContext.outputWriter()` to write results.
- [ ] Never write raw ANSI escapes into payloads.
- [ ] Avoided spinners, cursor movement, or full-screen redraws in redirected output.
- [ ] Distinguished plain text from ASCII and preserved UTF-8 when Vietnamese is needed.
- [ ] JSON/CSV follow stable schemas and contracts.
- [ ] Logs are separated from stdout when stdout carries machine-readable data.
- [ ] Verified output files using real downstream parsers or tools.
- [ ] Tested interactive, redirected, piped, and CI environments.

## References

- [Spring Shell Reference — Theming](https://docs.spring.io/spring-shell/reference/customization/styling.html)
- [Spring Shell Reference — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell Reference — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Spring Shell Reference — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell API — `CommandContext`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell Releases — v4.0.4](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4)
