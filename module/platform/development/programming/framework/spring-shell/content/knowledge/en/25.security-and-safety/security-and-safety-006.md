# Controlling History Persistence and Log Contents

Spring Shell can save commands entered by the user to support recalling them in later sessions. At the same time, Spring Boot writes operational application logs. These two types of data serve different purposes, yet both can contain account names, resource IDs, paths, parameters, or sensitive information.

Controlling history and logs requires answering four questions:

1. What kind of data is the application storing?
2. Where is the data stored and for how long?
3. Who can read, modify, or export that data?
4. Which fields must be removed, masked, or sanitized before writing?

This lesson focuses on Spring Shell 3.x, history configuration properties, the built-in `history` and `stacktrace` commands, separating logs from terminal output, and safe logging practices.

## 1. Distinguishing command history, application logs, and terminal output

Do not lump all data written to the screen or files into a single concept. Spring Shell and Spring Boot have distinct channels:

| Data type | Content | Purpose | Example |
|---|---|---|---|
| Command history | Command lines entered by the user | Recalling and searching prior commands | `inventory list --warehouse HN` |
| Application log | Events emitted by the app and libraries | Diagnostics, operations, auditing | `command.completed`, processing duration |
| Terminal output | Command results displayed to the user | Action feedback | `Updated 12 products.` |
| Stack trace | Exception chain and failure site | Technical failure diagnostics | Class names, methods, cause chain |
| Script file | Saved commands for replay | Automation | `deploy.script` |

Command history usually stores the literal command line and arguments. Application logs may contain data written by code via SLF4J/Logback or another logging framework. Terminal output may be captured by terminal emulators, transcripts, CI runners, or screen-recording tools.

**Disabling one channel does not automatically disable the others.** For example, disabling Spring Shell's history does not remove the command from Bash history, PowerShell transcripts, or the logs of a pipeline that invoked the application.

## 2. How does Spring Shell store command history?

In Spring Shell 3.x, command history is enabled by default and persisted to a file. The built-in `history` command displays previously executed commands; the command API also supports writing history to a file readable by the `script` command.

Key properties:

| Property | Effect |
|---|---|
| `spring.shell.history.enabled` | Enables or disables persisting history to a file; enabled by default |
| `spring.shell.history.name` | Sets the history filename |
| `spring.shell.config.location` | Specifies the config directory, including where the history file resides |
| `spring.shell.command.history.enabled` | Enables or disables the built-in `history` command; enabled by default |

If unconfigured, the filename is derived from `spring.application.name`, defaulting to `spring-shell.log`. The file is created in the current working directory. You can change the directory with `spring.shell.config.location`; this property supports the `{userconfig}` placeholder to target the user's shared configuration directory.

Example configuration for an inventory management application:

~~~yaml
spring:
  application:
    name: inventory-shell
  shell:
    history:
      enabled: true
      name: inventory-shell.history
    config:
      location: "{userconfig}/inventory-shell"
~~~

With this configuration, Spring Shell keeps history in a file named `inventory-shell.history` under the specified config directory. When deploying across multiple machines, clearly identify which disk this directory lives on, which OS user owns the file, and whether backup policies include history files.

## 3. Disabling history storage vs. disabling the history command

When the application handles sensitive data or runs in a shared environment, you may need to disable history persistence:

~~~yaml
spring:
  shell:
    history:
      enabled: false
~~~

This property controls saving history to disk. If you only want to hide the built-in `history` command, use:

~~~yaml
spring:
  shell:
    command:
      history:
        enabled: false
~~~

The two properties serve different purposes:

| Configuration | Impact |
|---|---|
| `spring.shell.history.enabled=false` | Disables saving command history to a file |
| `spring.shell.command.history.enabled=false` | Does not register the `history` command |
| Both `false` | Neither persists history to disk nor provides the command to view/export history |

Hiding the `history` command does not mean history is no longer saved. Conversely, disabling file persistence does not necessarily hide the `history` command from the command list. Choose the exact configuration for your objective.

If an older history file was already created before disabling the feature, changing configuration does not delete that file automatically. Handle legacy files according to retention policies: identify the owner, restrict read permissions, delete or archive on schedule, and inspect backups as well.

## 4. Protecting history files

A history file can hold more information than expected. A single command line might contain customer IDs, internal hostnames, internal paths, usernames, or tokens passed directly as arguments.

Insecure examples:

~~~text
shell:>auth login --username operator --password P@ssw0rd!
shell:>cloud deploy --api-token eyJhbGciOi...
~~~

If these lines are stored verbatim, anyone with read access to the history file can extract credentials. Apply these measures:

- Place the file inside a private user or application directory.
- Grant read/write permissions only to the required operator account.
- Never place history files in shared directories, public directories, or web-served folders.
- Verify file permissions after installation, upgrades, and backup restores.
- Define a retention period and procedure for purging old history.
- Where hardware/OS supports it, use disk or volume encryption.
- Restrict exporting history to external files; protect exported files like the original history file.

On Linux, `600` permissions are an example of restricting read/write access to the owner:

~~~bash
chmod 600 ~/.config/inventory-shell/inventory-shell.history
~~~

On Windows, configure ACLs so only the account running the application and administrators can read the file. Never rely on a folder being hidden or located under a user home directory in place of access control.

## 5. Do not pass secrets directly on the command line

The most effective measure is designing commands so secrets never appear in typed command lines. For example, instead of accepting a password or API token as an option, a command can:

- Prompt the user for the secret through a separate character-masked prompt.
- Read the secret from a configured secret manager or credential provider.
- Use workload identity or the deployment environment's authentication mechanism.
- Accept a reference to a secret, then resolve the real value from the secret store in the service layer.

Example invocation without placing a token on the command line:

~~~text
shell:>cloud deploy --environment staging --credential-ref production-deployer
~~~

The command receives only the reference `production-deployer`; the service retrieves the credential from protected storage. Never write the secret value to command history, application logs, exception messages, or output.

For commands invoked from an OS shell, risks also include Bash/PowerShell history, process arguments, CI/CD command echo, and script files. Disabling `spring.shell.history.enabled` does not address those channels. Design secret delivery to fit the runtime environment and restrict process access permissions.

### 5.1. Masking input does not mean masking history

A prompt can mask characters while the user types a password. However, if the main command still takes a secret as a command-line argument, that value may already enter command history before password handling even starts.

JLine provides `MaskingCallback` in supported versions, allowing transformation of what is displayed and what is added to history. `display()` determines what the user sees; `history()` determines what gets saved. When integrating JLine directly, the callback can replace a secret with mask characters or return `null`/empty string to omit the line from history.

Do not assume this callback applies automatically to every Spring Shell command. It must be attached to the exact `LineReader` receiving input; verify your JLine version and how the application configures its reader. For typical Spring Shell applications, the safest choice is never placing secrets on the command line at all.

## 6. The history command can export data

The built-in `history` command displays executed commands and can accept a file to save history to. The `History.history(File file)` API explicitly describes displaying or writing history to a file readable by `Script`.

Exporting history is useful for reproducing operations or converting a sequence of commands into a script. However, the exported file can contain literal sensitive arguments and end up shared over email, tickets, chat, or artifact repositories.

Before sharing a history file:

1. Open and inspect its contents.
2. Remove passwords, tokens, session IDs, personal data, and unnecessary internal details.
3. Replace secrets with placeholders or secret references.
4. Confirm the sanitized script will not accidentally execute destructive actions.
5. Store the file in a repository with appropriate access controls and retention limits.

Never use a raw history file as an official deployment script without review. History reflects typed actions, not a tested and approved automation workflow.

## 7. Controlling the stacktrace command

When a command throws an exception, Spring Shell normally prints a brief message. The framework remembers the most recent exception so the user can run the `stacktrace` command to inspect full details.

A stack trace can expose:

- Package, class, and method names and internal structure.
- Internal file paths or hostnames.
- SQL statements, URLs, query strings, or bucket names.
- Values embedded into exception messages.
- Data from external systems appearing in the cause chain.

In development environments, the `stacktrace` command is helpful for diagnostics. In shared production environments, you can disable this command:

~~~yaml
spring:
  shell:
    command:
      stacktrace:
        enabled: false
~~~

Disabling the `stacktrace` command only prevents users from running the built-in command to print error details. It does not replace log controls, exception handlers, or log file read permissions.

Spring Shell 3.x also includes the built-in `history` command; individual built-in commands can be toggled using `spring.shell.command.<command>.enabled`. Verify the active command list using `help` after configuring.

## 8. Separating logs from shell output

Spring Boot logs to the console by default. When running a REPL, logs can interleave with the prompt or mix with command output, making output hard to read and causing scripts to parse malformed data.

Spring Shell 3.2.8 documents silencing console logs by setting `logging.pattern.console` to an empty string and directing logs to a file with `logging.file.name`.

~~~yaml
logging:
  pattern:
    console: ""
  file:
    name: logs/inventory-shell.log
  level:
    root: INFO
    org.springframework.shell: INFO
~~~

With this configuration, application logs go to the file while the console suppresses the default log pattern. Commands can still return output to the user through Spring Shell's output mechanism.

During development, you can raise log levels for specific packages under inspection:

~~~yaml
logging:
  level:
    org.springframework.shell: DEBUG
    com.example.inventory: DEBUG
~~~

Do not leave broad `DEBUG` or `TRACE` logging enabled in production without checking what those loggers emit. Libraries or application code may log payloads, headers, queries, parameters, or exception messages.

When enabling file logging, protect the log directory and files using OS permissions. Specify an explicit storage path, configure log rotation/size limits, and set a retention policy. If logs reside on a shared volume, access must be restricted to the application identity.

## 9. Choosing log content by purpose

Operational logs and audit logs may require different levels of detail. Operational logs help diagnose performance and errors; audit logs record who performed significant actions, on which objects, and with what outcome.

Log meaningful events such as:

- Successful or failed authentication.
- Access denials or authorization violations.
- Changes to configuration, access controls, or critical data.
- Bulk deletion, export, import, or modification of data.
- Command failures due to validation or system errors.
- Long-running, cancelled, or abnormally completed tasks.

Commonly useful log fields:

| Field | Purpose | Notes |
|---|---|---|
| `timestamp` | Time of event | Use consistent formatting and synchronized clocks |
| `event` | Stable event name | For example `inventory.delete.completed` |
| `command` | Invoked command | Use the fixed command name, not the raw command line |
| `actorRef` | Reference to the actor | Use an internal ID or appropriate pseudonym |
| `resourceRef` | Target object | Log only the necessary identifier |
| `outcome` | Result | `SUCCESS`, `REJECTED`, `FAILED` |
| `durationMs` | Processing duration | Useful for operations |
| `correlationId` | Links logs belonging to one operation | Never use tokens or session secrets as a correlation ID |

Do not log entire request objects, full option maps, raw command lines, or payloads merely because they are convenient. Choose fields based on investigative and auditing needs.

## 10. Data that should never be logged

Never log the following directly:

- Passwords, PINs, API keys, access tokens, refresh tokens, and private keys.
- Cookies, session tokens, and service credentials.
- Database connection strings containing usernames/passwords.
- File contents, payloads, or queries with sensitive data unless strictly justified.
- Personal data that serves no operational or audit purpose.
- Payment data, government identifiers, or highly classified data.
- Exception messages that may contain secrets or payloads returned by external systems.

If you need to correlate events without storing raw data, consider pseudonymous IDs, keyed hashes, or reference codes. Unkeyed hashes over small or predictable domains can still be reversed via guessing; never use plain hashes as a substitute for secret protection.

User-facing messages and internal logs also serve different purposes. Users may receive a short message with an error reference code; protected logs may hold a reviewed stack trace for diagnostics.

## 11. Safe logging in Java

Use loggers with fixed message templates and separate arguments:

~~~java
private static final Logger log =
        LoggerFactory.getLogger(InventoryCommands.class);

log.info(
        "inventory.delete.completed actorRef={} itemCount={} durationMs={}",
        actorRef,
        deletedCount,
        durationMs);
~~~

Never concatenate strings directly from untrusted data:

~~~java
// Avoid: input data may contain CR/LF.
log.warn("Command rejected: " + userSuppliedReason);

// Better: use a fixed message template and sanitize data.
log.warn("command.rejected command={} reason={}",
        "inventory import",
        safeLogField(userSuppliedReason));
~~~

Example sanitization helper:

~~~java
private static String safeLogField(String value) {
    if (value == null) {
        return "(none)";
    }

    String normalized = value
            .replace('\r', ' ')
            .replace('\n', ' ');

    int maxLength = 160;
    return normalized.length() <= maxLength
            ? normalized
            : normalized.substring(0, maxLength);
}
~~~

Using SLF4J placeholders keeps message templates stable, but does not by itself completely prevent log injection. CR/LF characters in data can still forge additional log lines in some formatters. Sanitize untrusted data and use an encoder with escaping suited to the log format.

If the system supports structured logging, emit events as distinct JSON fields rather than formatting an arbitrary string. Keep field names stable, bound input lengths, and avoid embedding verbatim user data in messages.

## 12. Logging exceptions without leaking data

When logging exceptions, consider both the message and the cause chain. Exceptions can carry URLs with query strings, SQL statements, payloads, or authentication data inside their messages.

Example logging an error reference and error type:

~~~java
try {
    inventoryService.delete(itemId);
}
catch (InventoryAccessException ex) {
    String errorRef = UUID.randomUUID().toString();

    log.error(
            "inventory.delete.failed errorRef={} itemRef={} exceptionType={}",
            errorRef,
            itemRef,
            ex.getClass().getSimpleName());

    return "Unable to delete data. Error reference: " + errorRef;
}
~~~

If a stack trace is required for investigation, log it only to protected logs after confirming the exception and cause chain do not expose secrets. Never return `ex.getMessage()` or `ex.toString()` in user output without controlling its contents.

Some events require full stack traces; others need only an error type and reference ID. Choose the level of detail by event type rather than logging full stack traces for every input error.

## 13. Access control, integrity, and retention

Both logs and history are data requiring protection:

**Confidentiality:** restrict who can read files, directories, backups, and centralized log systems. An application account that only needs to append logs does not necessarily need permission to read all historical logs.

**Integrity:** restrict permissions to modify/delete logs, monitor access and tampering, and consider immutable copies or tamper detection when logs serve audit purposes.

**Availability:** configure log rotation, size limits, and alerts when log writes fail or disks approach capacity. Logs must never grow unbounded until they fill the disk and take down the application.

**Retention:** define retention periods based on operational, investigative, contractual, and legal requirements. Do not keep logs forever, and do not delete logs before mandatory retention expires.

**Log shipping:** when forwarding logs over untrusted networks, use secure transport protocols and verify data sources. Never send logs containing secrets to external services without approval and data review.

## 14. Example production configuration

The following example stores history in the user config directory, renames the history file, disables two commands that can expose sensitive data, and writes application logs to a file:

~~~yaml
spring:
  application:
    name: inventory-shell
  shell:
    history:
      enabled: true
      name: inventory-shell.history
    config:
      location: "{userconfig}/inventory-shell"
    command:
      history:
        enabled: false
      stacktrace:
        enabled: false

logging:
  pattern:
    console: ""
  file:
    name: logs/inventory-shell.log
  level:
    root: INFO
    org.springframework.shell: INFO
    com.example.inventory: INFO
~~~

In this configuration:

- History is still saved to a file under the configured name and directory.
- The built-in `history` command does not appear.
- The `stacktrace` command is unavailable to print full exceptions to the terminal.
- Spring Boot logs are directed to a file, avoiding mixing with shell output.
- The default log level is `INFO`.

If the application does not need command history persistence, set `spring.shell.history.enabled: false`. If history is needed for operations, keep the file in a protected location and ensure commands never accept secrets directly.

This is a sample configuration; file permissions, rotation, backups, and retention still need to be configured in the deployment environment.

## 15. Testing history and logging

Testing should verify more than whether a file was created. Verify contents, permissions, disabled behavior, and that sensitive data never appears.

| Scenario | What to verify |
|---|---|
| Running normal commands | History records commands according to configuration |
| Setting `spring.shell.history.enabled=false` | No history persistence file is created or updated |
| Setting `spring.shell.command.history.enabled=false` | The `history` command no longer appears in the command list |
| Setting `spring.shell.command.stacktrace.enabled=false` | The `stacktrace` command no longer appears in the command list |
| Configuring `spring.shell.history.name` | History file uses the configured filename |
| Configuring `spring.shell.config.location` | File is created inside the specified directory |
| Exporting history | Exported file is reviewed and protected like the original history |
| Entering secrets | Secret never appears in history, logs, exceptions, or output |
| Console logging disabled | Logs do not interleave into the prompt or command output |
| File logging enabled | Required events are still written to the file |
| Input containing CR/LF | Logs cannot be split across lines or forge events |
| Logs exceeding size limits | Rotation/retention works and the application handles it properly |
| User lacking log read access | Operating system denies file access |

Use a dummy canary string such as `TEST_SECRET_DO_NOT_LOG_123` in tests. After running commands and shutting down the application, inspect history, log files, output, and exported files to confirm the canary never appears where forbidden.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Disabling only the `history` command | History may still be persisted to a file | Also disable `spring.shell.history.enabled` if needed |
| Disabling only the history file | Users can still invoke the `history` command during the session | Separately disable `spring.shell.command.history.enabled` |
| Thinking disabling Spring Shell history is enough | Bash, PowerShell, CI, or terminal transcripts may still record commands | Redesign secret delivery and configure external channels |
| Passing passwords in options | Passwords appear in history or process arguments | Use a dedicated masked prompt or secret provider |
| Exporting history and sending the raw file | Leaks internal parameters and details | Review, sanitize, and protect exported files |
| Printing stack traces in shared environments | Exposes packages, paths, and data inside exceptions | Disable stacktrace command; write diagnostics to protected logs |
| Logging the entire command line | Logs secrets and personal data | Log command name and allowlisted fields only |
| Relying only on SLF4J placeholders | Still vulnerable to log injection via CR/LF | Sanitize input and use an escaping encoder |
| Leaving log sizes unbounded | Can fill disks or inflate storage costs | Configure rotation, size limits, and retention |
| Placing log files in shared folders | Other users can read operational data | Use a dedicated folder and least-privilege ACLs/permissions |
| Disabling console logs but forgetting file logs | Loss of essential diagnostic information | Verify file logging works before deploying |

## 17. Implementation workflow

1. Inventory every channel that can record commands or output: Spring Shell history, OS history, scripts, CI logs, terminal transcripts, and application logs.
2. Identify commands that may accept sensitive data; move secrets to masked prompts or secret providers.
3. Choose a history policy: disable persistence or store in a private directory with restricted permissions.
4. Configure `spring.shell.history.name` and `spring.shell.config.location` if changing the location.
5. Decide whether to expose the `history` and `stacktrace` commands in production.
6. Separate logs from terminal output via appropriate console/file configuration.
7. Design an event schema and allowlist of logged fields.
8. Sanitize untrusted data, bound lengths, and use a structured encoder when available.
9. Configure file permissions, rotation, backups, and retention periods.
10. Test with a canary secret, CR/LF inputs, file exports, and unprivileged users.

## 18. Summary

Command history and application logs are two separate data streams. Spring Shell 3.x enables file-based history persistence by default; use `spring.shell.history.enabled` to control persistence, `spring.shell.history.name` to rename the file, and `spring.shell.config.location` to change the directory. `spring.shell.command.history.enabled` controls only the `history` command, while `spring.shell.command.stacktrace.enabled` controls the command that prints exception details.

Never pass secrets directly on the command line, because values can surface in history, process arguments, scripts, or CI logs. Application logs should record only events and necessary fields; remove or mask credentials, bound user data, sanitize CR/LF characters, and protect log files with access controls, rotation, and retention. Test both contents and access permissions to ensure history and logs support operations without leaking data.

## References

- [Spring Shell 3.3 — History](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/history.html) — enabling/disabling history persistence, filenames, and storage locations.
- [Spring Shell 3.2.8 — Logging](https://docs.spring.io/spring-shell/reference/3.2/customization/logging.html) — silencing console logs and routing logs to a file with Spring Boot properties.
- [Spring Shell 3.3.0 History API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/commands/History.html) — the history command and file export support.
- [Spring Shell 3.3.0 History.Command API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/commands/History.Command.html) — marker interface for replacing the history command and properties to disable it.
- [Spring Shell 3.3.0 StandardCommandsAutoConfiguration API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/StandardCommandsAutoConfiguration.html) — registration conditions for built-in commands such as history and stacktrace.
- [Spring Shell 3.3 — Stacktrace](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/stacktrace.html) — how Spring Shell stores the last exception and displays stack traces.
- [Spring Boot Logging](https://docs.spring.io/spring-boot/reference/features/logging.html) — configuring logging frameworks, console output, and file output.
- [JLine 3.x History](https://jline.org/versions/3.x/docs/history/) — history mechanism, filtering, and managing entered command data.
- [JLine 3.30.6 LineReader API](https://javadoc.io/static/org.jline/jline/3.30.6/org/jline/reader/LineReader.html) — `readLine(...)` overload accepting `MaskingCallback`.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data to exclude, log injection, access control, integrity, and retention.
