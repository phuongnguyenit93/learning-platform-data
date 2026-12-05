# Reducing Banners or Startup Logs When Machine-Readable Output Is Needed

When running a Spring Shell CLI from scripts or integrating with another system, command output sometimes needs to be machine-readable such as JSON, CSV, or a single status line. ASCII banners, startup logs, and debug logs can mix into the data stream, causing parsers to fail reading the result.

Spring Boot provides dedicated properties to control the banner and startup information. The logging framework has its own configuration for log levels and destinations. These layers must be distinguished to minimize unnecessary display output while still retaining error details when the application encounters issues.

## 1. Distinguishing Banners, Startup Info, and Application Logs

Three output sources commonly appear when the application starts:

| Source | Example | Controlling Configuration |
|---|---|---|
| Spring Boot banner | ASCII logo and Spring Boot version | **spring.main.banner-mode** |
| Startup information | Application name, Java version, PID, active profiles | **spring.main.log-startup-info** |
| Framework and application logs | **INFO**, **WARN**, **ERROR**, service info | **logging.level.*** and logging configuration |

**spring.main.banner-mode** only controls the Spring Boot banner. It does not remove output printed by commands themselves, terminal UI prompts, or logs from other libraries.

Similarly, **spring.main.log-startup-info=false** disables the startup information logged by **SpringApplication**, including active profiles info. Other loggers can still write logs according to their configured levels.

## 2. Disabling the Spring Boot Banner via application.yml

To disable the banner when running the CLI, set **spring.main.banner-mode** to **off**:

~~~yaml
spring:
  main:
    banner-mode: "off"
~~~

In YAML, wrap **off** in quotes. Some YAML parsers interpret unquoted **off** as the boolean value **false**, whereas Spring Boot expects a value of **Banner.Mode**.

Alternatively, use an **application.properties** file:

~~~properties
spring.main.banner-mode=off
~~~

Spring Boot supports three modes:

| Value | Behavior |
|---|---|
| **console** | Prints the banner to **System.out** |
| **log** | Sends the banner through the configured logging system |
| **off** | Does not print the banner |

When commands must return JSON or CSV on stdout, **off** is usually the right choice. **log** mode still produces output through the logger and can appear on the console.

If the project has a **banner.txt** file on the classpath, **spring.main.banner-mode=off** still disables printing the banner. **spring.banner.location** only changes where the banner is loaded from; it does not disable the banner.

## 3. Reducing Startup Information

To omit startup information and active profiles logs, set:

~~~yaml
spring:
  main:
    log-startup-info: false
~~~

Or:

~~~properties
spring.main.log-startup-info=false
~~~

This property is useful when scripts need only the command result. It does not disable all logging and does not replace log level configuration.

If the application still needs diagnostic details, you can keep startup info in development or operational environments and disable it specifically for an automated execution profile.

For example, create a separate **application-machine.yml** file:

~~~yaml
spring:
  main:
    banner-mode: "off"
    log-startup-info: false
~~~

When the **machine** profile is activated via **--spring.profiles.active=machine**, these settings apply for that run. This cleanly separates script-oriented configuration from the default interactive configuration.

## 4. Setting Log Levels to Reduce Console Logging

Spring Boot lets you configure levels per logger using the **logging.level** prefix:

~~~yaml
logging:
  level:
    root: ERROR
~~~

With the configuration above:

- **ERROR** logs continue to be recorded.
- **WARN**, **INFO**, **DEBUG**, and **TRACE** logs are excluded from the root logger.
- Loggers with explicit levels may behave differently depending on inheritance configuration.

You can reduce framework logs while keeping business logs at a needed level:

~~~yaml
logging:
  level:
    root: ERROR
    org.springframework: WARN
    com.example.admin: INFO
~~~

This example still allows the application package to write **INFO** logs, so it is unsuitable if stdout must contain strictly JSON or CSV. Choose levels based on log destination and diagnostic requirements.

Commonly used levels:

| Level | Purpose |
|---|---|
| **TRACE** | Very deep details, usually used only during investigation |
| **DEBUG** | Information for development and debugging |
| **INFO** | Normal operational events |
| **WARN** | Unusual situations needing attention |
| **ERROR** | Errors causing an operation or component to fail |
| **OFF** | Disables the logger |

Avoid setting **root: OFF** just to clean machine-readable output if you still need to observe errors. Configuring **ERROR** or routing logs to stderr/files generally preserves better diagnostics.

## 5. Combining Settings for Machine Mode

A basic configuration for automated command execution:

~~~yaml
spring:
  main:
    banner-mode: "off"
    log-startup-info: false

logging:
  level:
    root: ERROR
~~~

In **application.properties**:

~~~properties
spring.main.banner-mode=off
spring.main.log-startup-info=false
logging.level.root=ERROR
~~~

This combination disables the banner, reduces startup info, and retains only error logs at the root configuration. Messages intentionally written to stdout by the command still appear; ensure the command prints only the data the script expects.

## 6. Passing Configuration When Running the JAR

Spring Boot properties can be set via JVM system properties:

~~~bash
java \
  -Dspring.main.banner-mode=off \
  -Dspring.main.log-startup-info=false \
  -Dlogging.level.root=ERROR \
  -jar target/admin-cli.jar \
  report export --format json
~~~

**-D...** options must appear before **-jar**. The JVM sets them as system properties before Spring Boot builds the environment.

Environment variables can also be used:

~~~bash
SPRING_MAIN_BANNER_MODE=off \
SPRING_MAIN_LOG_STARTUP_INFO=false \
LOGGING_LEVEL_ROOT=ERROR \
java -jar target/admin-cli.jar report export --format json
~~~

In PowerShell:

~~~powershell
$env:SPRING_MAIN_BANNER_MODE = 'off'
$env:SPRING_MAIN_LOG_STARTUP_INFO = 'false'
$env:LOGGING_LEVEL_ROOT = 'ERROR'
java -jar "target/admin-cli.jar" report export --format json
~~~

Environment variables work well in CI or containers because they can vary per deployment environment without modifying the JAR.

## 7. Configuring SpringApplication in Java

If you need to set this mode directly in startup code, instantiate **SpringApplication** and configure it before calling **run**:

~~~java
import org.springframework.boot.Banner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AdminCliApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(AdminCliApplication.class);

        application.setBannerMode(Banner.Mode.OFF);
        application.setLogStartupInfo(false);
        application.run(args);
    }
}
~~~

**setBannerMode(Banner.Mode.OFF)** disables the banner. **setLogStartupInfo(false)** disables startup information logged by **SpringApplication**. Log levels still need to be configured via logging properties or logging configuration.

If you call **SpringApplication.run(...)** directly, there is no instance to customize before running. When programmatic configuration is needed, instantiate it as shown above or use **SpringApplicationBuilder**.

## 8. Keeping stdout Clean for JSON or CSV

When another program reads stdout, treat stdout as a data stream with a strict contract. Do not print banners, progress messages, prompts, or logs in the middle of data.

A command invocation can capture output and redirect stderr to a file:

~~~bash
java -jar target/admin-cli.jar report export --format json \
  > report.json \
  2> admin-cli.log
~~~

This redirection separates logs only if the logging framework actually writes logs to stderr. If the console appender writes to stdout, **2>** cannot redirect those lines to the file.

A Logback configuration can route console logs to **System.err** via **logback-spring.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="WARN">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
~~~

With this configuration, **WARN** logs and above go to stderr; commands can use stdout for machine-readable data. If the application uses Log4j2 or JUL, configure the corresponding appender/handler rather than copying Logback XML.

## 9. Writing Logs to a File

Spring Boot supports **logging.file.name** and **logging.file.path**:

~~~yaml
logging:
  file:
    name: logs/admin-cli.log
~~~

The **logging.file.name** property adds file output alongside the default console output. Setting this property alone does not disable console logging.

If file-only logging is required, use the logging system's native configuration. With Logback, create **logback-spring.xml** and attach only a file appender to the root logger without adding a console appender. Rolling policies can be used to bound file size and retention duration.

Choose logging destinations by need:

| Destination | When to Use |
|---|---|
| stderr | Need to keep stdout clean while still seeing warnings/errors on the terminal |
| File | Batch runs or CI needing persisted logs for later inspection |
| Console stdout | Interactive user applications where logs do not interfere with data |
| No logging | Only when another diagnostic mechanism exists and log loss is acceptable |

## 10. Do Not Confuse the Banner with Command Output

**spring.main.banner-mode=off** only prevents Spring Boot from printing the startup banner. If a command writes any of the following, they will still appear:

- **System.out.println(...)** or **System.err.println(...)** in application code.
- Progress messages written by services or listeners.
- Prompts and terminal UI content in interactive mode.
- Default formatted output from commands or result handlers.

When building commands with machine-readable output, separate data generation from presentation. Write only JSON/CSV to stdout; send progress and diagnostic info to a logger or stderr.

Do not mix diagnostic messages into JSON, for example:

~~~text
Starting report export...
{"status":"ok","count":12}
~~~

A JSON parser expecting a single JSON document will fail when the first line is not JSON. The progress line should be sent to stderr or a log file.

## 11. Running Non-Interactively for Automated Tasks

When a command is invoked from cron, CI, or scripts, run in non-interactive mode and supply all required arguments. Never let a command wait on a prompt when no interactive terminal is present.

Example:

~~~bash
java -jar target/admin-cli.jar report export \
  --format json \
  --output "build/reports/daily report.json"
~~~

If a command requires confirmation, provide an explicit option such as **--yes** or **--force** according to the command design and verify authorization before performing dangerous operations. Do not rely on hidden prompts in scripts.

In Spring Shell 3.3.x and later, the non-interactive runner is enabled by default; the interactive runner must be explicitly enabled when opening a REPL. Regardless of which runner is used, banners and logging remain controlled by Spring Boot and logging configuration.

## 12. Verifying Output with Redirection

After configuring, run the command with stdout and stderr separated:

~~~bash
java -jar target/admin-cli.jar report export --format json \
  > result.json \
  2> startup-and-error.log
~~~

Verify:

1. **result.json** starts with a valid JSON character, with no banner or logs.
2. The JSON content parses cleanly with a tool like **jq**.
3. **startup-and-error.log** contains only logs or diagnostic messages.
4. The command returns the expected exit codes for success and failure cases.

Example JSON check:

~~~bash
jq . result.json
~~~

If **jq** reports an error at the very beginning of the file, inspect the first few lines to see which banner, log, or progress message is still leaking into stdout.

## 13. Testing Startup Configuration

You can test directly by launching the JAR in a child process and capturing the two streams separately:

~~~java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

Path stdoutFile = Path.of("build", "test-output.txt");
Path stderrFile = Path.of("build", "test-error.txt");
java.nio.file.Files.createDirectories(stdoutFile.getParent());

Process process = new ProcessBuilder(
        "java",
        "-Dspring.main.banner-mode=off",
        "-Dspring.main.log-startup-info=false",
        "-Dlogging.level.root=ERROR",
        "-jar",
        "target/admin-cli.jar",
        "report",
        "export",
        "--format",
        "json"
).redirectOutput(stdoutFile.toFile())
 .redirectError(stderrFile.toFile())
 .start();

boolean finished = process.waitFor(30, TimeUnit.SECONDS);
if (!finished) {
    process.destroyForcibly();
    throw new IllegalStateException("CLI process timed out");
}

int exitCode = process.exitValue();
String stdout = java.nio.file.Files.readString(stdoutFile);
String stderr = java.nio.file.Files.readString(stderrFile);
~~~

This example illustrates how to separate streams and enforce a timeout. In real tests, verify that stdout parses as JSON, stderr contains expected errors on failure, and the exit code reflects the command outcome.

## 14. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Banner still appears | Property not loaded or configuration overridden | Check active profiles, environment variables, and **spring.main.banner-mode** |
| YAML reports invalid banner mode type | Unquoted **off** | Use **banner-mode: "off"** |
| Banner disabled but Starting... log still appears | Only banner was disabled | Also set **spring.main.log-startup-info=false** |
| INFO logs still visible | Logger level not configured | Set **logging.level.root** or package-level logging |
| Errors no longer visible when running scripts | Root level set to **OFF** or logging disabled too broadly | Keep **ERROR** and route logs to stderr/file |
| Redirected **2>** but logs still end up in JSON file | Console appender writes to stdout | Configure appender target to **System.err** |
| **logging.file.name** still prints logs to console | This property adds file output, does not silence console | Use a custom file-only logging config if needed |
| JSON includes extra progress lines | Command or service prints messages itself | Move progress messages to stderr/logger |
| Active profiles log still appears | Startup info not disabled or another logger logs it | Check **spring.main.log-startup-info** and corresponding loggers |
| Output varies across profiles | Each profile has different logging config | Inspect loaded configuration for the active profile |
| Debug logs suddenly surge | **--debug** or **debug=true** was passed | Remove debug flags in machine-readable invocations |

## 15. Checklist for Machine-Readable Output

Before integrating a CLI with scripts or pipelines, verify:

1. Spring Boot banner is disabled with **spring.main.banner-mode: "off"** if not needed.
2. Startup information is disabled when unnecessary with **spring.main.log-startup-info=false**.
3. Log levels are configured so diagnostic errors are still captured.
4. stdout contains strictly contract-compliant command data.
5. Logs and progress messages are directed to stderr or a file.
6. **logging.file.name** is not mistaken for file-only mode.
7. Commands do not wait on prompts in non-interactive execution.
8. **--debug** or **--trace** are not enabled in normal pipelines.
9. JSON/CSV output is validated with a real parser.
10. Exit codes are tested separately for success and failure.

## 16. Practice Exercise

Create a **report export --format json** command that returns report data in JSON format:

1. Configure **spring.main.banner-mode** to **"off"**.
2. Configure **spring.main.log-startup-info=false**.
3. Set the root log level to **ERROR**.
4. Route console logs to stderr using **logback-spring.xml**.
5. Run the JAR and redirect stdout to **report.json**, stderr to **report.log**.
6. Use **jq** or a JSON parser to confirm the stdout file is valid JSON.
7. Trigger an error scenario and verify the error message still appears on stderr.
8. Verify a non-**0** exit code when the export fails.
9. Run again in interactive mode and compare prompt/output with non-interactive mode.

After completing the exercise, be able to explain why disabling the banner, disabling startup info, and routing loggers to stderr are three separate operations.

## References

- [Spring Boot 3.5 – SpringApplication and Banner](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html)
- [Spring Boot 3.5 – Logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html)
- [Spring Boot 3.5 – Logging How-to](https://docs.spring.io/spring-boot/3.5/how-to/logging.html)
- [Spring Boot 3.5 API – SpringApplication](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/SpringApplication.html)
- [Logback – ConsoleAppender](https://logback.qos.ch/manual/appenders.html#ConsoleAppender)
