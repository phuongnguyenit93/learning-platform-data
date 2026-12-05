# Log Verbosity Conventions and Debug Mode

A Spring Shell CLI typically runs directly in a terminal, inside scripts, or in pipelines. Users need to see clear command results, while operations teams need enough information to investigate failures. If every message is logged at `INFO`, the terminal quickly becomes noisy; if `DEBUG` or `TRACE` is enabled across the whole application, logs can grow huge and accidentally include sensitive data.

Establish log level conventions early, configure per profile, and raise verbosity only for the package under investigation. Spring Boot 3.x provides `logging.level`, logging groups, profile-specific configuration, file rotation, and structured logging. Spring Boot's `--debug` flag is a diagnostic mode for a core set of loggers; it does not mean every application logger is set to `DEBUG`.

## Distinguishing Command Output from Diagnostic Logs

In a Spring Shell application, two kinds of output serve different purposes:

| Type | Audience | Contents |
|---|---|---|
| Command output | User running the command or program calling the CLI | Business results, data tables, success/failure messages, and next steps |
| Application log | Operators, support teams, and log collection systems | Execution milestones, durations, loggers, technical status, exceptions, and correlation IDs |

Do not use `System.out.println()` or `System.err.println()` instead of a logging framework. In commands, return results via return values or Spring Shell's output writer. In services and components, use an SLF4J logger. This lets levels, appenders, file rotation, format, and log destinations be configured independently of command content.

If users pipe command results to a file or another tool, diagnostic logs must not corrupt the data format. For CLIs outputting JSON/CSV, configure an appropriate appender so logs go to `stderr` or a separate file, then test both streams in a real environment. Spring Boot logs to the console by default; configuring a file via `logging.file.name` adds file output and does not automatically turn off console output.

## Meaning of Each Log Level

Levels are ordered from least severe/most verbose to most severe. A logger set to `INFO` emits only `INFO`, `WARN`, and `ERROR` requests; `DEBUG` and `TRACE` requests are ignored.

| Level | Use When | Example in a CLI |
|---|---|---|
| `TRACE` | Tracing internal steps in fine detail, usually enabled only briefly | Parser traces, processing loops, filtered protocol exchanges |
| `DEBUG` | Diagnostic details helping developers follow execution flow | Loaded 24 records, selected `staging` profile, retry attempt 2 |
| `INFO` | Normal operational events worth tracking | Import started, export completed, service connection succeeded |
| `WARN` | Unusual conditions where the app continues or recovers | Using default value, retry after timeout, skipping a malformed row |
| `ERROR` | An operation or business step failed and needs attention | Unable to connect to service, import failed, transaction rolled back |
| `OFF` | Disables logging for the configured logger | Use intentionally for specific loggers only; never hide required audit/security events |

Logback and SLF4J use the order `TRACE < DEBUG < INFO < WARN < ERROR`. Spring Boot also accepts `FATAL` in level configuration; Logback does not have a distinct `FATAL` level and maps it to `ERROR`.

A practical convention for Spring Shell:

- `INFO`: log operation start/end milestones, version, active profile, and overall outcome.
- `WARN`: log skipped records, fallbacks, retries, or suboptimal configuration that can still proceed.
- `ERROR`: log failed operations with the exception and operation ID for tracing.
- `DEBUG`: log technical decisions, counts, durations, and non-sensitive intermediate states.
- `TRACE`: use only when isolating a specific flow; turn off after investigation.

Do not log an `INFO` line for every record inside a large loop. Log total counts, duration, and error count at the end of the operation; use `DEBUG`/`TRACE` only when per-item detail is truly necessary.

## Loggers, Root Level, and Level Inheritance

SLF4J creates loggers by name, typically class names. Logger names form a package hierarchy. A logger without an explicit level inherits the level from its nearest configured ancestor, ultimately falling back to the root logger.

Example:

```text
root = INFO
└── com.example.customercli = DEBUG
    ├── command = DEBUG
    ├── service = DEBUG
    └── repository = INFO
```

In this configuration, `com.example.customercli.command` inherits `DEBUG`, while `com.example.customercli.repository` has an explicit level of `INFO`. Child loggers without a declared level take the effective level from their nearest parent. That is why the root level should stay relatively stable and verbosity should be raised only on the package under investigation.

Example using SLF4J in a service:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class CustomerImportService {

    private static final Logger log =
            LoggerFactory.getLogger(CustomerImportService.class);

    void importCustomers(String operationId, int rowCount) {
        log.info("Customer import started operationId={} rows={}",
                operationId, rowCount);

        log.debug("Validating import options operationId={}", operationId);

        try {
            // Perform import.
            log.info("Customer import completed operationId={}", operationId);
        } catch (RuntimeException ex) {
            log.error("Customer import failed operationId={}", operationId, ex);
            throw ex;
        }
    }
}
```

Use fixed message templates and `{}` placeholders instead of string concatenation. This lets the logging framework defer formatting when the level is disabled and reduces the risk of input data altering message structure. Placeholders do not prevent log injection by themselves; untrusted data still must be sanitized/encoded appropriately for the encoder and log format.

## Setting Levels in application.yaml

Spring Boot configures levels via `logging.level.root` and `logging.level.<logger-name>`. Example `application.yaml`:

```yaml
logging:
  level:
    root: INFO
    com.example.customercli: INFO
    org.springframework.shell: WARN
    org.springframework.boot: WARN
```

The package names above are examples; replace them with your application's actual packages. Keeping `root` at `INFO` preserves important operational milestones and errors without turning on excessive logs from dependencies.

When investigating a specific package, you can override via a command-line property at startup:

```bash
java -jar customer-cli.jar \
  --logging.level.com.example.customercli.service=DEBUG
```

Or use an environment variable for a package:

```bash
LOGGING_LEVEL_COM_EXAMPLE_CUSTOMERCLI_SERVICE=DEBUG \
  java -jar customer-cli.jar
```

Spring Boot's environment variable rules replace dots with underscores, remove hyphens, and convert to uppercase. This works well for package loggers. Because relaxed binding lowercases variable names, you cannot target a class logger with uppercase letters this way; for a specific class logger, use a config file or `SPRING_APPLICATION_JSON`.

## Using Logging Groups to Adjust Multiple Loggers

When adjusting a group of related loggers together, Spring Boot supports `logging.group.<group-name>`. Boot includes two common built-in groups:

| Group | Main Member Loggers |
|---|---|
| `web` | `org.springframework.core.codec`, `org.springframework.http`, `org.springframework.web`, and several web infrastructure loggers |
| `sql` | `org.springframework.jdbc.core`, `org.hibernate.SQL`, and related SQL loggers |

You can enable the `sql` group at `DEBUG` in development:

```yaml
logging:
  level:
    root: INFO
    sql: DEBUG
```

You can define custom groups for your application's modules:

```yaml
logging:
  group:
    customer-import: com.example.customercli.importer,com.example.customercli.csv
    remote-api: com.example.customercli.remote,com.example.customercli.http
  level:
    root: INFO
    customer-import: DEBUG
    remote-api: INFO
```

When troubleshooting an import failure, raise only `customer-import` instead of turning on `DEBUG` across the entire application. If a group includes SQL or HTTP loggers, verify beforehand whether logs could print sensitive input data, query parameters, headers, or payloads.

## Separating Configuration by Profile

A CLI commonly runs in local, test, staging, and production environments. Put shared configuration in `application.yaml`, then create `application-{profile}.yaml` files for log level differences.

`application.yaml`:

```yaml
logging:
  level:
    root: INFO
    com.example.customercli: INFO
```

`application-dev.yaml`:

```yaml
logging:
  level:
    root: INFO
    com.example.customercli: DEBUG
    com.example.customercli.remote: TRACE
```

`application-prod.yaml`:

```yaml
logging:
  level:
    root: INFO
    com.example.customercli: INFO
    org.springframework: WARN
```

Activate a profile at launch:

```bash
SPRING_PROFILES_ACTIVE=dev java -jar customer-cli.jar
```

PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar .\customer-cli.jar
```

The `dev` profile can increase logging for application packages for diagnostics. Do not set `TRACE` for all of Spring or SQL in production. External config outside the JAR, environment variables, and command-line arguments can override profile files; command-line properties have higher precedence than config data. When log levels differ from expectations, check active profiles and overriding property sources before changing logger settings.

## Distinguishing --debug, --trace, and logging.level

Spring Boot provides diagnostic flags at startup:

```bash
java -jar customer-cli.jar --debug
```

`--debug` instructs a core set of Spring Boot, embedded container, and Hibernate loggers to log more detail. It does not set all application loggers to `DEBUG`.

`--trace` is similar, raising trace logging for another core set of loggers, including parts of Spring and Hibernate schema generation:

```bash
java -jar customer-cli.jar --trace
```

To enable application loggers, configure `logging.level` explicitly:

```bash
java -jar customer-cli.jar \
  --logging.level.com.example.customercli=DEBUG
```

Distinguish these usages:

| Approach | Effect |
|---|---|
| `--debug` | Selective debug mode for Spring Boot core loggers and select libraries |
| `--trace` | Selective trace mode for core loggers designated by Spring Boot |
| `--logging.level.com.example.customercli=DEBUG` | Sets an explicit level for the application logger/package |
| `logging.level.root: DEBUG` | Enables DEBUG for root and inheriting child loggers; can produce huge log volume |

`--debug` and `--trace` are process startup flags, not Spring Shell commands run after the REPL opens. In scripts/CI, place them appropriately before application startup and enable them only for the duration of investigation.

## Controlled Debugging Policy

Never enable global debug in production configuration just to investigate a single bug. Follow this sequence:

1. Identify the relevant package/logger from the stack trace or existing logs.
2. Enable `DEBUG` for the narrowest possible package or logging group.
3. Reproduce once using dummy data or masked data.
4. Collect logs over a short time window and attach an operation/correlation ID.
5. Restore the logger to its previous level or remove the runtime override.
6. Review collected logs before sharing them outside the operations team.

If `TRACE` is required, record who requested it, start time, end time, and log storage location. Set a deadline so it is not left enabled. Never let a debug profile become the default profile for production releases.

## Changing Log Levels at Runtime

If the application includes Spring Boot Actuator and the `loggers` endpoint is enabled, operators can inspect effective levels and update loggers without restarting. The web endpoints typically look like:

```text
GET  /actuator/loggers/com.example.customercli
POST /actuator/loggers/com.example.customercli
```

Read current configuration:

```bash
curl http://localhost:8080/actuator/loggers/com.example.customercli
```

Set a logger to `DEBUG`:

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"configuredLevel":"DEBUG"}' \
  http://localhost:8080/actuator/loggers/com.example.customercli
```

Clear the explicit level so the logger inherits from its parent:

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{}' \
  http://localhost:8080/actuator/loggers/com.example.customercli
```

The examples above work only when Actuator is present, the endpoint is exposed, and a web management endpoint is running. In a CLI without a web server, do not assume these URLs exist; use management/JMX mechanisms or a protected internal tool instead.

If the endpoint is exposed, allow access only from management networks or via proper authentication/authorization. Never expose `loggers` publicly. Anyone permitted to change levels could turn on `TRACE`, ballooning log volume or exposing sensitive data. Audit who made the change, which logger, old/new levels, and the timestamp.

## Writing Logs to Files and Limiting Disk Usage

Spring Boot logs to the console by default. To also write to a file, configure `logging.file.name` or `logging.file.path`:

```yaml
logging:
  file:
    name: logs/customer-cli.log
```

If only `logging.file.path` is set, Boot creates `spring.log` inside that directory. If both `name` and `path` are set, `name` is used and `path` is ignored. Relative file paths are resolved from the working directory.

With Logback, rolling policies can be configured via Spring Boot properties:

```yaml
logging:
  file:
    name: logs/customer-cli.log
  logback:
    rollingpolicy:
      file-name-pattern: "${LOG_FILE}.%d{yyyy-MM-dd}.%i.gz"
      max-file-size: 20MB
      total-size-cap: 500MB
      max-history: 14
```

Key properties:

| Property | Meaning |
|---|---|
| `logging.logback.rollingpolicy.file-name-pattern` | Archive filename pattern |
| `logging.logback.rollingpolicy.max-file-size` | Maximum size before rotation |
| `logging.logback.rollingpolicy.total-size-cap` | Maximum combined size of archives |
| `logging.logback.rollingpolicy.max-history` | Maximum number of archive files retained |
| `logging.logback.rollingpolicy.clean-history-on-start` | Whether to clean archives on application startup |

Spring Boot rotates files by default at 10 MB and retains up to 7 archives under standard Logback configuration. The example values above customize that policy. Choose sizes and retention windows based on disk capacity, CLI invocation frequency, audit requirements, and organizational retention policies.

For one-shot CLIs running in pipelines/containers, logging to the console for runtime collection is usually preferable. For long-lived CLIs on servers, log files require clear rotation, access permissions, backups, and retention. Never let log files grow unbounded or write into directories readable by untrusted users.

## Structured Logging and Correlation IDs

Plain-text logs are easy to read in a terminal. When shipping logs to centralized systems, structured JSON enables filtering by level, operation ID, service, logger, and timestamp.

Spring Boot 3.4 supports built-in JSON formats such as ECS, GELF, and Logstash. Example enabling ECS for console and file:

```yaml
logging:
  structured:
    format:
      console: ecs
      file: ecs
    ecs:
      service:
        name: customer-cli
        version: 1.4.0
        environment: production
```

If using a custom Logback/Log4j2 configuration, configure encoders/layouts using the system properties provided by Spring Boot so structured logging works properly. Never assume switching to JSON automatically filters secrets; the application still decides which fields are logged.

For multi-step commands, put an operation ID in MDC so related log lines can be queried together:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

class ExportService {

    private static final Logger log = LoggerFactory.getLogger(ExportService.class);

    void export(String operationId) {
        MDC.put("operationId", operationId);
        try {
            log.info("Export started");
            // Perform export.
            log.info("Export completed");
        } finally {
            MDC.remove("operationId");
        }
    }
}
```

Clear MDC in `finally` so data from a previous command does not appear in logs of a subsequent task when threads are reused. Never put access tokens, emails, account numbers, or PII into correlation IDs. Use random/opaque IDs and log only minimal metadata.

## Protecting Logs When DEBUG/TRACE Is Enabled

Debug logs can capture more data than expected: SQL, query parameters, headers, file paths, request contents, configuration, or user data. Before enabling high verbosity, identify which loggers might print sensitive data.

Never log directly:

- Passwords, API tokens, refresh tokens, cookies, session IDs, or Authorization headers.
- Private keys, encryption keys, or database connection strings containing credentials.
- Sensitive personal data or full payloads when unnecessary.
- Import/export file contents containing customer information.
- Entire objects whose `toString()` exposes secret fields.

Log allowlisted metadata instead:

```java
// Unsafe: request.toString() may contain tokens and personal data.
log.debug("Remote request: {}", request);

// Better: log only allowlisted operational metadata.
log.debug("Calling remote API operationId={} method={} target={}",
        operationId, "POST", "/customers/import");
```

User-supplied data can contain newline characters or delimiters. Sanitize/encode untrusted data before logging to prevent log injection. Parameterized logging keeps message templates stable but does not by itself prevent CR/LF injection; structured encoders must escape values according to the format.

Some SQL or HTTP loggers can record queries and bind values. Enable them only once you understand what will be logged and are testing with non-sensitive data. In particular, never enable bind parameter tracing in production just to inspect a query.

## Logging Conventions for Spring Shell Commands

For each command, standardize the following milestones:

| Moment | Level | Fields to Log |
|---|---|---|
| Command start | `INFO` | command name, operation ID, loggable actor ID, profile |
| Input validated | `DEBUG` | operation type, input counts, filtered processing options |
| Calling dependency | `DEBUG` | service name, attempt, duration, or non-sensitive endpoint alias |
| Retry/fallback | `WARN` | safe reason, attempt, next decision |
| Success | `INFO` | operation ID, processed count, duration |
| Failure | `ERROR` | operation ID, error code, exception |

Do not log the same exception at every layer. If the service logs the stack trace and the command logs it again, logs are duplicated. Pick one layer responsible for logging the full exception; other layers can return a concise user message with the operation ID.

User messages should be helpful without exposing internal details:

```text
Unable to connect to customer service. Reference ID: op-7f3a.
Check network connectivity or see operational logs for details.
```

Internal logs can include the necessary exception and stack trace, while still omitting secrets and unnecessary payloads.

## Inspecting Effective Logging Configuration

When logs are missing or too noisy, check in order:

1. Which profile is active?
2. What is `logging.level.root` set to?
3. Does the specific logger have its own level or inherit from a parent?
4. Is a command-line argument, environment variable, or external config overriding it?
5. Is the application using Logback, Log4j2, or JUL?
6. Are logs going to console, file, or another appender?
7. If Actuator is present, inspect `configuredLevel` and `effectiveLevel` of the logger.

Actuator's `GET /actuator/loggers/{logger-name}` returns both the configured level and effective level. If `configuredLevel` is null, the logger typically inherits from an ancestor; `effectiveLevel` shows the level actually in effect.

For file configuration, check `logging.file.name`, `logging.file.path`, directory write permissions, and the working directory. For custom Logback configs, verify that loggers have the right appenders and whether `additivity` causes duplicate log entries.

## Logging Verification Matrix

| Scenario | What to Verify |
|---|---|
| Root `INFO` | `INFO`, `WARN`, `ERROR` appear; `DEBUG`/`TRACE` do not appear |
| Application package `DEBUG` | Only the selected package increases verbosity |
| Child logger with explicit level | Child level overrides inherited level |
| `--debug` at startup | Core loggers increase detail; app loggers do not automatically become DEBUG |
| `--trace` at startup | Only Boot's selected core loggers emit trace |
| `dev` profile | Designated packages run at DEBUG/TRACE |
| `prod` profile | Root and app keep defined operational levels |
| Environment override | Package-level logger picks up the env var |
| File output | Logs write to the expected path with rotation |
| Structured JSON | Each event parses cleanly and includes required fields |
| MDC | Operation ID appears on related lines and is cleared after the operation |
| Secret sentinel | Dummy password/token never appears in console, file, exceptions, or JSON |
| CR/LF input | Input cannot forge extra log records |
| Actuator logger endpoint | Only authorized principals can view/change levels |
| CLI output redirection | Logs do not corrupt JSON/CSV or script output |

Use a dummy sentinel string in tests, such as `fake-token-do-not-log`, and search for it in captured logs and output. Never use real credentials in tests or support screenshots.

## Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Added `--debug` but app logs stay at INFO | `--debug` configures only a core set of loggers | Set `logging.level.<package>=DEBUG` |
| Enabling root DEBUG floods logs | All child loggers inherit DEBUG | Keep root INFO; raise levels for specific packages/groups |
| Environment variable does not change class logger | Relaxed binding lowercases variable names | Use config files or `SPRING_APPLICATION_JSON` for class loggers |
| `dev` profile has no effect | Profile not active or overridden by a higher-precedence source | Check active profiles and property sources |
| Log file is missing | `logging.file.name/path` unset, wrong working directory, or missing write permissions | Check properties and directory permissions |
| Log file grows unbounded | Rotation not configured or using a logging backend other than Logback | Configure rolling policy for your logging backend |
| Duplicate log entries | Appender attached to both child and root loggers with inappropriate additivity | Inspect logger hierarchy and appender references |
| Enabling SQL debug exposes data | Query/bind loggers print statements and parameters | Enable under strict control, filter data, and disable after investigation |
| Logs corrupt command output | Console logs mix with JSON/CSV or tables | Separate streams/appenders, write to file or stderr, and test redirection |
| JSON logs still contain secrets | Structured formats do not redact automatically | Allowlist fields and strip secrets before logging |
| Forged multi-line log entries | Input contains CR/LF or delimiters | Sanitize/encode inputs and bound length |
| Unauthorized access to Actuator logger endpoint | Endpoint exposed without auth/network restrictions | Restrict management endpoints and audit level changes |

## Debugging Operational Workflow

1. Use `INFO` as the default level for root and application packages.
2. Log `WARN` for recoverable anomalies and `ERROR` for failed operations.
3. Define logging groups for modules frequently investigated together.
4. Separate `dev` and `prod` profiles; never put global `DEBUG`/`TRACE` in production config.
5. When debugging is needed, raise levels for the narrowest package/group and set a disable deadline.
6. Use `--debug`/`--trace` only when diagnosing Spring Boot core loggers.
7. Use file rotation or structured logging suitable for the deployment environment.
8. Attach operation/correlation IDs, but never put PII or secrets into MDC.
9. Verify redaction, log injection protection, read permissions, and retention before sharing logs.
10. Restore original levels, audit the change, and verify log volume returns to normal.

Good log level conventions keep the terminal focused on useful information while keeping operational logs detailed enough for investigation. Set stable defaults, scope verbosity increases tightly, and always check for sensitive content before releasing or sharing logs.

## References

- [Spring Boot 3.4 — Logging](https://docs.spring.io/spring-boot/3.4/reference/features/logging.html): default console logging, `--debug`/`--trace`, levels, logging groups, file output, rolling policies, and structured logging.
- [Spring Boot 3.4 — Externalized Configuration](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html): property source precedence, command-line properties, external config, and profile-specific files.
- [Spring Boot 3.4 — Profiles](https://docs.spring.io/spring-boot/3.4/reference/features/profiles.html): active profiles and profile-specific configuration.
- [Spring Boot 3.4 — Actuator Loggers Endpoint](https://docs.spring.io/spring-boot/3.4/api/rest/actuator/loggers.html): viewing, setting, and clearing logger levels at runtime.
- [Logback Manual — Architecture](https://logback.qos.ch/manual/architecture.html): logger hierarchy, level inheritance, and log event selection rules.
- [Logback Manual — Configuration](https://logback.qos.ch/manual/configuration.html): configuring loggers, appenders, levels, and additivity.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to omit/mask, log injection, protection, monitoring, and log retention.
