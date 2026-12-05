# Passing Configuration and Input Data Reproducibly

A CLI task can only be re-run reliably when you know exactly which configuration, input data, and commands it used. If one run picks up configuration from a default file, another picks it up from environment variables, and data is typed directly in the terminal, it becomes very hard to explain why two runs produced different outcomes.

With Spring Shell 4.x, you should cleanly separate four types of input: **application configuration**, **command parameters**, **business data files**, and **scripts containing multiple commands**. Spring Boot provides externalized configuration to load settings from YAML, properties, environment variables, JVM system properties, and command-line properties. Spring Shell's `NonInteractiveShellRunner` executes a single command or a script file. This article combines these mechanisms into an auditable and reproducible execution workflow.

## 1. Distinguishing Configuration, Command Parameters, and Input Data

Three types of data commonly appear in an import invocation:

```bash
java -jar catalog-cli.jar customer-import \
  --input=./data/customers.csv \
  --batch-size=500 \
  --dry-run
```

- **Application configuration:** default values or environment-specific behavior, such as default batch size, date format, timezone, and service endpoints.
- **Command parameters:** values applying only to this invocation, such as the file to import, run ID, dry-run mode, or an overridden batch size.
- **Business data:** the contents of CSV/JSON files or other data processed by the command.
- **Script:** a text file containing a sequence of Spring Shell commands to execute in order.

Do not confuse a script file with a data file. `@commands.txt` is a list of commands; `--input=customers.csv` points to the data processed by a single command.

| Input type | Example | Appropriate management location |
|---|---|---|
| Shared configuration | `catalog.import.batch-size` | `application.yml`, profile, environment, or JVM property |
| Per-run parameters | `--input`, `--dry-run`, `--run-id` | Command options/arguments |
| Large data | `customers.csv`, `orders.json` | Dedicated file, object storage, or identified data source |
| Operation sequence | `@commands.txt` | Spring Shell script managed alongside automation workflows |
| Secrets | API token, database password | Secret store or config tree; never embedded in scripts |

Clear classification helps operators know which values must stay fixed for reproducibility, which vary per run, and which data must be protected.

## 2. Externalizing Configuration Outside Commands

Spring Boot supports externalized configuration from multiple sources. You can keep defaults in `application.yml`, override per environment with `application-prod.yml`, or supply external configuration files outside the artifact at deployment time.

Example `application.yml`:

```yaml
catalog:
  import:
    batch-size: 500
    charset: UTF-8
    date-pattern: yyyy-MM-dd
    zone-id: UTC
    locale: en-US
    delimiter: ","
```

Profile-specific configuration files can override selected values. Example `application-automation.yml`:

```yaml
catalog:
  import:
    batch-size: 250
```

Activate the `automation` profile when running the application. How to pass profiles is covered in a later section; for a non-interactive CLI, place startup configuration in environment or JVM properties to reserve process arguments for Spring Shell commands.

### Using `@ConfigurationProperties` to Bind Structured Configuration

When multiple related properties exist, use `@ConfigurationProperties` instead of scattering `@Value` annotations across commands or services.

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "catalog.import")
public record ImportProperties(
        @Min(1) int batchSize,
        @NotBlank String charset,
        @NotBlank String datePattern,
        @NotBlank String zoneId,
        @NotBlank String locale,
        @NotBlank String delimiter) {
}
```

Register configuration properties scanning on the application class:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
@ConfigurationPropertiesScan
public class CatalogCliApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogCliApplication.class, args);
    }
}
```

With the appropriate Bean Validation dependency present, constraints like `@Min` and `@NotBlank` catch misconfiguration immediately at startup. Services can receive `ImportProperties` via constructor injection and share the same bound configuration.

To enable Jakarta Validation constraints on configuration properties, add `spring-boot-starter-validation` to the application.

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerImportService {

    private final ImportProperties properties;

    public CustomerImportService(ImportProperties properties) {
        this.properties = properties;
    }

    public int defaultBatchSize() {
        return properties.batchSize();
    }
}
```

With record-based configuration, values are grouped into an immutable object that is easy to inspect and record in a run report.

## 3. Understanding Precedence of Configuration Sources

When the same property appears in multiple sources, Spring Boot applies a precedence order. Higher-priority sources override lower-priority ones. For a typical CLI application, remember this general order from lowest to highest:

1. Default values declared by the application.
2. Configuration in files packaged inside the JAR.
3. Profile-specific configuration files packaged inside the JAR.
4. Configuration files and profile files external to the JAR.
5. Operating system environment variables.
6. Java system properties (`-Dkey=value`).
7. `SPRING_APPLICATION_JSON`.
8. Spring Boot command-line properties (`--key=value`).

The full order also includes sources such as `@PropertySource`, JNDI, and servlet parameters, which typically do not appear in a standalone CLI. Consult the Externalized Configuration documentation for your exact Spring Boot version if the application uses any of those sources.

For example, suppose `catalog.import.batch-size` is set to `500` in `application.yml`, `250` in `application-automation.yml`, and `100` in the `CATALOG_IMPORT_BATCH_SIZE` environment variable. When the `automation` profile is active, the environment variable takes precedence over configuration files and resolves to `100`.

Operators should never have to guess which property wins. For every run that needs to be reproducible, record the active profile, config file paths, key environment variables (excluding secrets), and passed overrides.

## 4. Choosing `spring.config.location` or `spring.config.additional-location` Properly

Spring Boot provides two properties commonly used to load configuration outside the JAR:

- `spring.config.location`: replaces the default locations where Spring Boot searches for configuration files.
- `spring.config.additional-location`: adds new configuration locations alongside the default locations. Values from additional locations can override default values.

In most deployment scenarios, `spring.config.additional-location` is preferable because it retains defaults packaged inside the application.

Example `config/automation.yml` file:

```yaml
catalog:
  import:
    batch-size: 1000
    charset: UTF-8
    date-pattern: yyyy-MM-dd
    zone-id: UTC
    locale: en-US
    delimiter: ","
```

You can specify this file via a JVM system property before `-jar`:

```bash
java \
  -Dspring.shell.interactive.enabled=false \
  -Dspring.config.additional-location=file:./config/automation.yml \
  -jar catalog-cli.jar \
  customer-import --input=./data/customers.csv --run-id=import-2026-11-26
```

If the configuration file must exist, do not use the `optional:` prefix. When the file is missing, the application will fail at startup with a configuration error instead of silently running with defaults.

If you need to replace all default search locations, use `spring.config.location`. Be careful because packaged `application.yml` files may no longer be loaded unless added back to the location list.

## 5. Separating Startup Configuration from Spring Shell Command Arguments

Spring Shell 4 runs in interactive mode by default. To execute commands from process arguments, set `spring.shell.interactive.enabled=false`. The non-interactive runner executes a single command or script file and exits.

A common point of confusion is that Spring Boot also reads application arguments starting with `--` and by default exposes them in the Spring `Environment` as command-line properties. These properties have higher precedence than configuration files. Therefore, if you use the same command line for both Boot configuration and command options, clearly distinguish which tokens belong to which layer.

A reproducible convention:

- Put startup properties such as profile, config location, and interactive mode in environment variables or JVM `-D` flags before `-jar`.
- Put the command name and business options after the JAR name.
- Never use the same name for a Spring Boot property and a command option if they have different meanings.
- Do not pass all business configuration through dozens of options on every run; store defaults in a versioned configuration file.

Example:

```bash
java \
  -Dspring.shell.interactive.enabled=false \
  -Dspring.profiles.active=automation \
  -Dspring.config.additional-location=file:./config/automation.yml \
  -jar catalog-cli.jar \
  customer-import --input=./data/customers.csv --batch-size=750 --dry-run
```

Here, the `-D...` flags before `-jar` are JVM system properties read by Spring Boot as startup configuration. The tokens after the JAR name are the command and options processed by Spring Shell.

If an application explicitly calls `SpringApplication.setAddCommandLineProperties(false)`, Spring Boot will not add a `CommandLinePropertySource` to the `Environment`. That setting only changes how Boot exposes command-line arguments as properties; it does not change Spring Shell's parser syntax. Keep bootstrap configuration in environment/JVM properties and test the application's runner if you alter command-line property handling.

In CI environments, you can set the same values via environment variables. Spring Boot uses relaxed binding, so dots in property names become underscores and variable names are uppercased:

```bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
SPRING_PROFILES_ACTIVE=automation \
SPRING_CONFIG_ADDITIONAL_LOCATION=file:./config/automation.yml \
java -jar catalog-cli.jar @commands.txt
```

In PowerShell:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
$env:SPRING_PROFILES_ACTIVE = "automation"
$env:SPRING_CONFIG_ADDITIONAL_LOCATION = "file:./config/automation.yml"
java -jar .\catalog-cli.jar "@commands.txt"
```

## 6. Passing Business Data via Identified Files

For large data such as CSV, JSON, or XML, pass the file path via an option rather than putting data contents on the command line. Example:

```text
customer-import --input=./data/customers.csv --run-id=import-2026-11-26
```

A command can declare:

```java
import java.nio.file.Path;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class CustomerCommands {

    private final CustomerImportService importService;

    public CustomerCommands(CustomerImportService importService) {
        this.importService = importService;
    }

    @Command(name = "customer-import", description = "Import customers from a CSV file")
    public String importCustomers(
            @Option(longName = "input", required = true) String input,
            @Option(longName = "run-id", required = true) String runId,
            @Option(longName = "batch-size") Integer batchSize,
            @Option(longName = "dry-run", defaultValue = "false") boolean dryRun) {

        Path inputFile = Path.of(input);
        return importService.importFile(inputFile, runId, batchSize, dryRun);
    }
}
```

`batchSize` uses the `Integer` wrapper to distinguish when the caller omitted the option. The service can fall back to the configured `ImportProperties.batchSize()` when `batchSize == null`; if the operator passes `--batch-size`, that value overrides only the current run.

### Define the Working Directory Explicitly

Relative paths like `./data/customers.csv` are resolved against the process working directory. When run from another directory, the exact same command may read a different file or fail to find it.

To re-run accurately:

- Set the working directory explicitly in scripts/CI.
- Or pass absolute paths.
- Log the normalized path in the run log.
- Verify the file exists and is readable before starting the import.

Do not rely on an IDE's or personal terminal's current directory when deploying automation.

## 7. Pinning Encoding, Timezone, and Data Formats

The exact same input file can produce different results if the application reads it with a different charset, timezone, or parsing rules. Explicitly configure all environment-dependent values:

| Setting | Value to declare | Example |
|---|---|---|
| Encoding | UTF-8 or standardized charset | `charset: UTF-8` |
| Date | Explicit date pattern | `date-pattern: yyyy-MM-dd` |
| Timezone | Timezone name or UTC | `zone-id: UTC` |
| Locale | Explicit locale for parsing/formatting | `locale: vi-VN` or `en-US` |
| CSV delimiter | Fixed delimiter character | `delimiter: ","` |
| Decimal separator | Standardized decimal mark | `.` |
| Sort order | Explicit processing order | `customer-id ASC` |

Example reading a file with an explicitly configured charset:

```java
import java.io.BufferedReader;
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;

Charset charset = Charset.forName(properties.charset());
try (BufferedReader reader = Files.newBufferedReader(inputFile, charset)) {
    // Parse rows with the configured date pattern and delimiter.
}
```

The snippet above assumes the service received `ImportProperties` via constructor injection and `inputFile` is a validated path. For dates and times, never use the host machine's default timezone if business results depend on timestamps. For decimals, never let the parser infer commas or periods from the host machine's locale.

## 8. Running Multiple Commands via `@file` Scripts

In Spring Shell 4, `NonInteractiveShellRunner` supports running a single command or a script containing multiple commands. A script is passed by placing `@` before the file name in process arguments.

Example `commands.txt`:

```text
help
customer-import --input=./data/customers.csv --run-id=customers-2026-11-26 --dry-run
customer-import --input=./data/orders.csv --run-id=orders-2026-11-26 --dry-run
```

Run the script:

```bash
java \
  -Dspring.shell.interactive.enabled=false \
  -Dspring.config.additional-location=file:./config/automation.yml \
  -jar catalog-cli.jar \
  @commands.txt
```

Each line is a Spring Shell command. Keep scripts in version control or release them alongside the automation suite so you can review the exact sequence of operations executed.

The `@commands.txt` script is not the command's CSV/JSON input data file. It contains command syntax; each command can reference its own data file via `--input`.

### Script Organization Rules

- One command per line for readability and traceability.
- Document goals and execution order using comments in the syntax supported by your running Spring Shell version.
- Use clear data file names and run IDs.
- Never put passwords or tokens directly in scripts.
- Keep paths stable or pin the working directory before running.
- Separate input validation, dry-run execution, and data-writing runs into distinct commands if the workflow requires verification.

## 9. Do Not Assume a Script File Replaces Stdin

`@commands.txt` is the mechanism for loading **command lines** in the Spring Shell non-interactive runner. It does not automatically turn file contents into stdin for a business command.

If a command needs to read data from stdin, the application must explicitly implement and test stdin reading. Without such a contract, use an option like `--input=path/to/file.csv` to specify the data source explicitly. This makes logging, permission checks, and data checksum calculation straightforward.

Do not assume that a Unix-style command like `cat data.csv | java -jar app.jar import` will automatically feed CSV contents into a command parameter. Pipe behavior depends on how the application reads `System.in` or an input provider; Spring Shell's non-interactive runner does not define a universal stdin convention for all business commands.

## 10. Managing Secrets Separately from Scripts and Command Arguments

Never pass passwords, API tokens, or private keys directly in scripts or command options if avoidable. These values can appear in shell history, process listings, CI logs, or run reports.

For deployments that support mounted secret files, Spring Boot can load configuration as a config tree:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
```

Example volume layout:

```text
/run/secrets/
  catalog.api-token
  catalog.database.password
```

The file name becomes the property name; the file content becomes the value. Services can read these properties via `@ConfigurationProperties` or `Environment`. In systems with a secret manager, use an appropriate integration to provision secrets scoped to the workload's permissions and lifecycle.

Add the `optional:` prefix only if the application is genuinely allowed to start when the secret directory is not mounted. For mandatory credentials, keep the location required and validate necessary properties at startup.

Secrets should never be written into reproducibility manifests. Record only the secret source or secret version if your secret management system provides a safe identifier; never record secret values or hashes that could assist brute-forcing weak secrets.

## 11. Creating a Manifest to Record Each Run

To reproduce an import run, saving the command alone is not enough. You must record the application version, configuration, profile, input data, and parameters that affect the outcome.

Example manifest without secrets:

```yaml
run:
  id: customers-2026-11-26
  command: customer-import
  application-version: 1.4.2
  spring-shell-version: 4.0.4
  active-profile: automation
  config-file: config/automation.yml
  config-sha256: 9b1d...example
  input-file: data/customers.csv
  input-sha256: 2a7c...example
  input-size-bytes: 184320
  charset: UTF-8
  date-pattern: yyyy-MM-dd
  zone-id: UTC
  locale: en-US
  delimiter: ","
  batch-size: 500
  dry-run: true
```

The checksum strings in the example illustrate format only; in real deployments, compute actual SHA-256 digests over configuration and data files. If a config file contains secrets, do not store the raw file or the checksum of the entire secret-bearing file in a public location; separate non-sensitive configuration from secrets and record a safe version/identifier for the secret source.

Compute checksums on Linux:

```bash
sha256sum config/automation.yml data/customers.csv
```

On macOS:

```bash
shasum -a 256 config/automation.yml data/customers.csv
```

On Windows PowerShell:

```powershell
Get-FileHash .\config\automation.yml -Algorithm SHA256
Get-FileHash .\data\customers.csv -Algorithm SHA256
```

The manifest should be stored alongside pipeline logs or artifacts. It identifies exactly which data and parameters produced an outcome and makes comparing two runs straightforward.

## 12. Inspecting Effective Configuration Before Running

When a property evaluates differently from expectations, inspect sources in precedence order. For applications with Spring Boot Actuator and authorized management endpoints, `env` and `configprops` help identify the winning property source and bound values. Never expose these endpoints publicly just to debug a CLI.

In a small CLI application, you can provide a diagnostic command that prints only non-sensitive settings:

```java
@Command(name = "config-show", description = "Show effective import settings")
public String showConfig() {
    return "batch-size=" + properties.batchSize()
            + ", charset=" + properties.charset()
            + ", date-pattern=" + properties.datePattern()
            + ", zone-id=" + properties.zoneId()
            + ", locale=" + properties.locale()
            + ", delimiter=" + properties.delimiter();
}
```

Never print tokens, passwords, or the entire `Environment`. A diagnostic command should whitelist the properties allowed for display and indicate their source if the application can inspect origins.

You can enable config logging at trace level during troubleshooting:

```bash
java -Dlogging.level.org.springframework.boot.context.config=TRACE \
  -Dspring.shell.interactive.enabled=false \
  -jar catalog-cli.jar config-show
```

Trace logs can expose file paths or configuration details. Enable them only in controlled environments and review logs before sharing.

## 13. Example of a Reproducible Automation Workflow

A customer import pipeline can be organized into these artifacts:

```text
automation/
├── config/
│   └── automation.yml
├── scripts/
│   └── import-customers.txt
├── data/
│   └── customers.csv
└── runs/
    └── customers-2026-11-26.yml
```

`config/automation.yml` holds batch size, charset, date format, timezone, locale, and delimiter. `scripts/import-customers.txt` holds commands. `data/customers.csv` holds the data. The manifest in `runs/` records version, profile, checksums, and actual parameters.

Run a dry-run first:

```bash
java \
  -Dspring.shell.interactive.enabled=false \
  -Dspring.profiles.active=automation \
  -Dspring.config.additional-location=file:./automation/config/automation.yml \
  -jar catalog-cli.jar \
  customer-import \
  --input=./automation/data/customers.csv \
  --run-id=customers-2026-11-26 \
  --dry-run
```

After reviewing the dry-run output, run the official script or command with the recorded run ID. For data-writing operations, services should support idempotency or duplicate-run guards keyed by run ID if business rules require it. Re-running the same input must not accidentally create duplicate records or apply side effects twice.

## 14. Common Errors

| Symptom | Cause | How to resolve |
|---|---|---|
| Re-running the same command yields different results | Different profile, env, or config file | Record the active profile, config sources, and checksums |
| Property does not pick up values from external file | Misused `spring.config.location` or path | Use `spring.config.additional-location` when supplementing and check the `file:` URI |
| Values in file get overridden unexpectedly | Environment, JVM, or command-line property has higher precedence | Inspect property source order and overrides |
| Spring Shell reports unrecognized `--spring.config...` | Bootstrap property placed after JAR name and treated as command input | Move properties to environment or `-D` before `-jar` |
| Input file not found in CI | Different working directory from dev environment | Use a fixed working directory or absolute path |
| CSV misreads accented Vietnamese characters | Charset is not pinned | Explicitly specify UTF-8 and inspect the actual file |
| Dates shift by a day or hours | Timezone or date format depends on host machine | Pin date pattern and zone ID |
| Script runs but does not read CSV | Confusing `@commands.txt` with data stdin | Use `--input` to point to the business file or implement stdin explicitly |
| Secrets appear in logs | Passing tokens/passwords via options or printing full configuration | Use a secret store/config tree and redaction |
| Re-running import creates duplicate data | Command lacks run ID/idempotency | Define a run key and duplicate-handling policy |

## 15. Pre-CI/CD Checklist for Scripts

- [ ] Separated application configuration, command options, data files, and scripts.
- [ ] Default configuration lives in versioned files and is bound via `@ConfigurationProperties`.
- [ ] Defined profiles and override sources for each environment.
- [ ] Used `spring.config.additional-location` when adding external files outside the JAR; understood that `spring.config.location` replaces default locations.
- [ ] Set `spring.shell.interactive.enabled=false` for non-interactive runs.
- [ ] Placed bootstrap configuration in environment variables or JVM `-D` flags before `-jar`.
- [ ] Process arguments after the JAR contain only commands and per-run control values.
- [ ] Data files have stable paths, explicit charsets, and clear formats.
- [ ] Pinned timezone, locale, delimiter, and processing order if they affect results.
- [ ] `@file` scripts contain only commands; data files are passed separately to commands.
- [ ] Secrets are supplied via a secret store/config tree, never embedded in scripts or manifests.
- [ ] Recorded run ID, application version, config checksum, and input checksum.
- [ ] Provided dry-run, input validation, and appropriate idempotency before side effects.
- [ ] Verified re-running the exact same artifact, config, and input in an equivalent environment.

## References

1. [Spring Shell 4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html) – interactive/non-interactive mode and the `spring.shell.interactive.enabled` property.
2. [Spring Shell 4 – `NonInteractiveShellRunner` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html) – executing a single command or script file with the `@` prefix.
3. [Spring Boot 4 – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) – configuration sources, precedence order, external files outside JAR, config locations, config trees, and `@ConfigurationProperties`.
4. [Spring Boot 4 – Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html) – activating profiles and profile override rules.
5. [Spring Boot – Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties) – binding structured configuration and validation.

A run is reproducible when the command, profile, effective configuration, data, formats, and application version are all explicitly determined. Store configuration in versioned files, pass data through identified files, keep secrets separate from scripts, and record a manifest for every run. This organization allows anyone to audit and re-run the exact same workflow without guessing hidden values from a personal terminal.
