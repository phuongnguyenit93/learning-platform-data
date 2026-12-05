# Logs Mixing Into Output Break JSON or CSV

A Spring Shell command may return JSON or CSV for scripts, CI/CD, or downstream programs to parse. If the output includes extra lines such as the Spring Boot banner, INFO logs, prompts, debug notices, or text printed directly by libraries, the parser treats those lines as data and fails.

For example, the expected JSON file contains only an array:

```text
[
  {"id":"P101","name":"Portal"},
  {"id":"P102","name":"Inventory"}
]
```

Yet the actual output begins with a log line:

```text
2026-11-26 09:15:12 INFO 12345 --- [main] c.e.shell.ProjectApplication : Starting ProjectApplication
[
  {"id":"P101","name":"Portal"},
  {"id":"P102","name":"Inventory"}
]
```

A JSON parser has no idea the first line is a log entry. It only sees invalid tokens before the opening array bracket. For CSV, log lines may be parsed as the first record or skew column counts.

To fix this properly, identify where each stray line originates and route command data and diagnostic information to their respective channels. Spring Shell 3.4.3 provides dedicated guidance for console logs mixing with command output; Spring Boot also provides properties to disable the banner, suppress startup info, and configure log files.

## 1. Distinguish Output Sources

Not every line appearing before the result comes from logging. Classify the source before applying a fix:

| Observed Content | Potential Source | What to Check |
| --- | --- | --- |
| ASCII art block and version line | Spring Boot banner | Check spring.main.banner-mode |
| Starting..., Started..., No active profile... | Spring Boot startup information | Check spring.main.log-startup-info |
| Timestamp, INFO/WARN/ERROR level, logger name | Logging system | Check logging.pattern.console and appenders |
| shell:> line or input prompt | Interactive runner | Check command execution mode |
| Debug, progress, or greeting text printed by app | Application code or library | Search for System.out/System.err and output writers |
| Structured result lines | Command | Check serializer and data formatting |

Disabling the banner does not disable logging. Lowering the log level does not remove prompts. Configuring logging will not stop a library from calling System.out.println directly. Each source must be handled with its corresponding mechanism.

## 2. Reproduce and Capture stdout and stderr Separately

First, run the command and save both streams to separate files to see where the noise lands:

```bash
./bin/spring-shell project export-json > stdout.txt 2> stderr.txt
```

Inspect the start of each file:

```bash
head -n 20 stdout.txt
head -n 20 stderr.txt
```

If JSON output sits inside stdout.txt alongside log lines, parsers reading stdout will fail. If logs go to stderr.txt while stdout.txt holds only JSON, you can pipe stdout directly to a parser without mixing streams:

```bash
./bin/spring-shell project export-json 2> diagnostics.log | jq .
```

However, never assume Spring Boot logs always go to stderr. Where logs are written depends on the logging implementation and active appender; default console settings may write to the same console stream as command output. Redirecting **2>** separates only stderr. If logs are printed to stdout, they will still break JSON/CSV.

Do not use **2>&1** when your goal is separating data from diagnostics. That merges stderr into stdout, mixing both types of output back into one stream.

If verifying process output in Java tests, use **ProcessBuilder** and redirect each stream to its own file:

```java
Path stdoutFile = Files.createTempFile("shell-output-", ".json");
Path stderrFile = Files.createTempFile("shell-error-", ".log");

Process process = new ProcessBuilder(
        nativeOrJarLauncher,
        "project",
        "export-json"
)
        .redirectOutput(stdoutFile.toFile())
        .redirectError(stderrFile.toFile())
        .start();

int exitCode = process.waitFor();
String json = Files.readString(stdoutFile);
String diagnostics = Files.readString(stderrFile);

assertThat(exitCode).isZero();
assertThat(json).startsWith("[");
```

The example uses **nativeOrJarLauncher** to represent the command launching the app in tests; for an executable JAR, pass **java** as the executable and add **-jar** plus the JAR path before the command name. Writing to separate files avoids sequential pipe-reading deadlocks and makes it easy to tell which stream contains unwanted text.

## 3. Disable Spring Boot Banner and Startup Information

If the stray lines are the ASCII banner, set:

```yaml
spring:
  main:
    banner-mode: off
```

Values of **spring.main.banner-mode**:

| Value | Behavior |
| --- | --- |
| console | Print banner to console |
| log | Send banner through logger |
| off | Do not generate banner |

If the extra lines look like Starting..., Started..., or No active profile set..., set:

```yaml
spring:
  main:
    log-startup-info: false
```

You can combine them:

```yaml
spring:
  main:
    banner-mode: off
    log-startup-info: false
```

These two properties only control the banner and startup info. Other loggers during context initialization, database connection pools, or application code can still emit logs. If the parser still fails after disabling both, inspect the logging system and command output next.

## 4. Disable Console Logging While Keeping Logs in a File

This is the direct fix when the logging framework injects lines into command output. Spring Shell 3.4.3 instructs setting the console logging pattern to an empty string:

```yaml
logging:
  pattern:
    console: ""
```

If logs are still needed for troubleshooting, configure file output at the same time:

```yaml
logging:
  pattern:
    console: ""
  file:
    name: logs/spring-shell.log
  level:
    root: INFO
```

With Spring Boot's default logging configuration:

- Console logging produces no log lines on the console.
- Loggers still write to the file specified by logging.file.name.
- INFO, WARN, and ERROR levels are retained in the file per the configured log level.
- Commands continue writing output via the shell output writer.

A common pitfall: setting **logging.file.name** alone adds file output; it does not disable console logging. To keep logs in a file without polluting stdout, configure **logging.pattern.console: ""** as well.

Relative paths like **logs/spring-shell.log** resolve relative to the process's working directory. Ensure the directory exists or the process user has permissions to create it and write files. In production environments, use an absolute path and an appropriate log rotation policy.

### Why Not Just Set Root Level to WARN?

The following configuration only suppresses logs below WARN:

```yaml
logging:
  level:
    root: WARN
```

WARN and ERROR entries can still appear on the console and corrupt JSON/CSV. When a contract guarantees stdout contains only structured data, turn off console logging or route logs to a file or separate stream. Log levels reduce verbosity—they do not guarantee clean stdout.

Do not set **logging.level.root: OFF** just to fix parser failures. Doing so also hides operational warnings and errors. When disabling console output, preserve an inspectable diagnostic channel.

## 5. Pass Configuration in a Way Compatible with Spring Shell

Spring Shell 3.4.3 notes that passing logging settings as shell command-line options is not supported as a way to configure logging. Do not assume the following command will always be parsed as Spring Boot configuration:

```bash
java -jar spring-shell.jar --logging.pattern.console= project export-json
```

Arguments after the JAR name enter Spring Shell's command parsing flow; that option may be interpreted as a command option or cause a syntax error. Use one of the following methods to configure logging before commands run:

**application.yml file**

```yaml
spring:
  main:
    banner-mode: off
    log-startup-info: false

logging:
  pattern:
    console: ""
  file:
    name: logs/spring-shell.log
```

**Environment variables**

```bash
SPRING_MAIN_BANNER_MODE=off \
SPRING_MAIN_LOG_STARTUP_INFO=false \
LOGGING_PATTERN_CONSOLE="" \
LOGGING_FILE_NAME=logs/spring-shell.log \
java -jar spring-shell.jar project export-json
```

**JVM system properties**

```bash
java \
  -Dspring.main.banner-mode=off \
  -Dspring.main.log-startup-info=false \
  -Dlogging.pattern.console= \
  -Dlogging.file.name=logs/spring-shell.log \
  -jar spring-shell.jar project export-json
```

**-D...** options must appear before **-jar**. The Java launcher handles them as JVM system properties; arguments after the JAR filename are application arguments.

If the properties are set properly yet logs still appear, check active profiles, external config files, and higher-precedence property sources. Spring Boot loads config data, environment variables, and system properties in precedence order; a value from a higher-priority source can override application.yml.

## 6. Inspect Custom Logback or Log4j2 Configurations

The **logging.pattern.console** property works with Spring Boot's default logging setup. If your project supplies a custom logging config file, verify where appenders actually write.

Common files:

| Logging Implementation | Configuration File |
| --- | --- |
| Logback | logback-spring.xml, logback.xml |
| Log4j2 | log4j2-spring.xml, log4j2.xml |
| Java Util Logging | logging.properties |

Spring Boot initializes logging before the ApplicationContext is created. Therefore, setting logging properties via **@PropertySource** on a **@Configuration** class is usually too late to govern early logging. Use application.yml, external config, environment variables, JVM system properties, or a logging configuration file loaded at startup.

If custom appenders exist:

1. Locate console appenders and check their target stream.
2. Check whether root and package loggers attach that appender.
3. Check additivity to prevent a log event from writing through multiple appenders.
4. Confirm the file appender works and has write permissions.
5. Check whether a profile or logging.config selects a different configuration file in the target environment.

Do not simply delete appenders without replacing them with another log destination if operations still rely on diagnostics. Route logs to a file, log collector, or stderr according to the application's contract.

## 7. Write Command Output Through the Shell Output Writer

Another source of pollution is application code writing data or status messages straight to standard output. In Spring Shell 4.x, the recommended way to write command output is obtaining a **PrintWriter** from **CommandContext.outputWriter()**:

```java
@Command(name = "project export-json")
public void exportJson(CommandContext context) throws JsonProcessingException {
    String json = objectMapper.writeValueAsString(projectService.findAll());

    context.outputWriter().println(json);
    context.outputWriter().flush();
}
```

**System.out.println(...)** writes straight to the JVM's stdout stream. That output bypasses writers managed by the shell or test client and injects itself into the stdout stream a script expects to parse. Classify output cleanly:

| Content | Where to Write |
| --- | --- |
| JSON/CSV or command results | CommandContext.outputWriter() |
| Debug info, progress, timings | Logger |
| Warnings/errors meant for callers separately | Logger/appender configured for stderr or file |
| Exported report files | Dedicated writer/stream opened and managed by the command |

Do not print lines like **Exporting data...**, **Done**, or stack traces to stdout when the command promises pure JSON/CSV. If progress reporting is needed, write it to a logger or a separate progress channel documented by the application.

Do not both write to **outputWriter()** and return the same string if the framework also prints the return value. That can print the payload twice.

## 8. Check Prompts and the Interactive Runner

If stray lines consist of prompts, cursor control codes, or ANSI characters, the culprit may be the interactive shell rather than logging. Commands intended for pipelines should run in non-interactive mode per your Spring Shell version's configuration.

Check:

- Is the interactive runner enabled in the script environment?
- Is the application waiting on a prompt or reading input?
- Does the command render progress bars, spinners, or ANSI colors?
- Does output contain terminal control sequences?

For commands returning machine-readable data, do not launch an interactive terminal session. If a single command must support both interactive use and automation, ensure the non-interactive branch prints no prompts, custom banners, or spinner animations.

## 9. Distinguish Log Noise from Malformed JSON/CSV

Not every parse failure is caused by logging. Inspect the error location and surrounding text:

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| JSON fails on the very first character | Banner, log, or prompt precedes JSON | Inspect the first lines of stdout |
| Valid JSON at start followed by INFO line at end | Log written after command output or during shutdown | Inspect full stdout and shutdown loggers |
| JSON contains ANSI escape characters | Colors or terminal control sequences | Disable color/progress UI in non-interactive mode |
| CSV has an extra header or trailing record | Log or notice mixed into stream | Open file in a text editor and check line by line |
| CSV fails on a middle column | Unescaped comma, quote, or newline in a field | Check CSV serializer and validate with a CSV parser |
| JSON fails mid-object | Serializer, encoding, or truncated payload | Inspect output writer, exceptions, and exit code |

If stdout starts with valid JSON yet the parser fails inside a data field, stop tweaking logging config. Inspect the serializer, UTF-8 encoding, character escaping, and input data.

For CSV, a value like **Portal, Billing** must be properly quoted. Without quoting, parsers split it into two columns even when zero logs interfere. That is a CSV formatting bug, not a logging issue.

## 10. Validate Output Using Real Parsers

After applying a fix, verify output with real parsers instead of eyeballing the terminal:

**JSON**

```bash
./bin/spring-shell project export-json > result.json
jq -e . result.json
```

If the command returns an array, verify its type:

```bash
jq -e 'type == "array"' result.json
```

**CSV**

Validate CSV files using the CSV parser in your pipeline's language or tooling. Do not simply count commas per line, because valid CSV fields can contain commas or newlines inside quotes.

Verify additionally:

- stdout contains only the documented format.
- stderr contains no duplicated payload data.
- Exit code reflects command success or failure.
- Log file contains sufficient diagnostic details.
- Output stays identical when launched from a different working directory.
- No banner, prompt, or ANSI control sequence appears in machine-readable output.

A Bash pipeline can preserve the command's exit status when piping to a parser using **set -o pipefail**:

```bash
set -o pipefail
./bin/spring-shell project export-json | jq -e 'type == "array"'
```

Do not rely solely on **jq**'s exit status to conclude the command succeeded if the pipeline drops upstream process exit codes.

## 11. Step-by-Step Troubleshooting Workflow

When receiving errors like **Invalid JSON**, **CSV parse error**, or scripts failing to parse output:

1. Run the command and save stdout and stderr to separate files.
2. Inspect the beginning and end of stdout for banners, startup logs, prompts, or stray lines.
3. If it is the banner, set **spring.main.banner-mode=off**.
4. If it is startup information, set **spring.main.log-startup-info=false**.
5. If it is logger output, set **logging.pattern.console: ""** and configure **logging.file.name**.
6. If logs still appear, check custom appenders, active profiles, logging.config, and overriding property sources.
7. If noise comes from application code, move diagnostics to a logger and command data to **CommandContext.outputWriter()**.
8. If prompts or ANSI codes appear, switch to the non-interactive runner and disable progress UI.
9. Re-run the JSON/CSV parser against stdout.
10. Check the exit code and confirm logs are still written where needed.

## 12. Common Issues Table

| Symptom | Cause | Resolution |
| --- | --- | --- |
| JSON starts with INFO timestamp line | Console logger writes to stdout | Set empty console pattern and write logs to a file |
| JSON starts with ASCII banner | Spring Boot banner is enabled | Set spring.main.banner-mode=off |
| JSON contains Starting/Started lines | Startup information is enabled | Set spring.main.log-startup-info=false |
| Set logging.file.name yet console still logs | File output was added without disabling console | Combine with empty logging.pattern.console |
| WARN/ERROR still leaks after setting root WARN | WARN/ERROR logs are still allowed | Disable console appender/pattern, not just log level |
| Logging properties passed after JAR name have no effect | Spring Shell parses trailing arguments as commands; logging CLI properties are not supported that way | Use application.yml, env vars, or -D before -jar |
| Logs still appear despite empty console pattern | Custom Logback/Log4j2 appender or code printing to console | Inspect logging.config file and appenders |
| Greeting text leaks into JSON | ApplicationReadyEvent/listener prints to console | Move to logger or restrict to interactive mode |
| Payload printed twice | Both wrote to writer and returned the same string | Choose a single output mechanism |
| Parser fails mid-CSV | Unescaped CSV field | Use a compliant CSV serializer/parser |
| Output contains color codes or spinner | Interactive UI or ANSI output | Run non-interactively and disable color/progress |
| No logs left for debugging after fix | Disabled all logging or set root level OFF | Enable file logging and check write permissions |

## 13. Prevention Checklist

- Clearly designate stdout for command data and loggers for diagnostics.
- Disable the banner when commands output JSON/CSV.
- Disable startup information when not needed in machine-readable pipelines.
- Set **logging.pattern.console: ""** whenever console output must remain clean.
- Use **logging.file.name** to retain logs after silencing console logging.
- Never assume **logging.file.name** disables the console automatically.
- Never treat root level WARN as a guarantee of clean stdout.
- Never pass logging properties as command options after the JAR name.
- Check custom Logback/Log4j2 appenders and active profiles.
- Use **CommandContext.outputWriter()** to write command payloads in Spring Shell 4.x.
- Avoid **System.out.println(...)** for logging or progress messages.
- Run non-interactively when output is piped into parsers.
- Verify CSV escaping and JSON serialization independently from logging.
- Test stdout, stderr, exit code, and log files as independent outputs.

## References

- [Spring Shell 3.4.3 — Logging](https://docs.spring.io/spring-shell/reference/3.4/customization/logging.html)
- [Spring Shell 4.0.3 — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell 4.0.3 — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Spring Boot 3.4 — Logging](https://docs.spring.io/spring-boot/3.4/reference/features/logging.html)
- [Spring Boot 3.4 — SpringApplication and Startup Information](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html)
- [Spring Boot 3.4 — Externalized Configuration](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html)