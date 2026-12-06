# Environment-Specific Configuration Without Secrets in Source Code

A Spring Boot application integrated with MyBatis needs datasource, timeout, pool, and log level settings to vary across development, test, and production environments. Operational parameters can live in configuration managed alongside source code, while passwords, tokens, and access keys must be supplied from the runtime environment's secret sources.

Good organization keeps a single artifact across environments, places varying values into Spring Boot's external configuration system, and defines clear secret sources. MyBatis receives the Spring-configured datasource; there is no need to embed passwords into mapper XML or SQL statements.

## 1. Classify Values Before Putting Them in Configuration

| Category | Examples | Typical management |
|---|---|---|
| MyBatis functional config | Mapper locations, camel-case mapping | Can be managed with source code |
| Operational parameters | Pool size, timeout, log level | Sensible defaults in config, overridden per environment |
| Environment identifiers | Database name, schema, endpoint | Externalized as needed; assess system sensitivity |
| Secrets | Database password, token, private key | Secret manager, mounted secret files, or platform secret injection |

Usernames or URLs are not always secrets, though URLs can carry credentials if written in credential-embedded form. Do not assume an entire URL is safe to log publicly without checking its structure.

A placeholder in source code is not a password; the actual runtime value is what must be protected.

## 2. Keep Shared Configuration Secret-Free

`application.yml` can hold stable choices:

```yaml
spring:
  application:
    name: catalog-service

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 10
```

The example has no password, production host, or real account. Mapper paths and mapping policies can remain identical across environments.

Do not create separate builds just to swap URLs or passwords. Runtime configuration reduces the number of artifacts to manage and prevents baking secrets into JARs.

Timeout and pool numbers in this lesson only illustrate externalization. Real values should be chosen according to workload, database limits, and application query behavior.

## 3. Use Profiles for Environment Differences, Not for Storing Passwords

Resource layout:

```text
application.yml
application-dev.yml
application-test.yml
application-prod.yml
mybatis/mapper/...
```

`application-dev.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/catalog_dev}
    username: ${DB_USERNAME:catalog_dev}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: ${DB_POOL_SIZE:5}
```

`application-prod.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: ${DB_POOL_SIZE:20}

mybatis:
  configuration:
    default-statement-timeout: ${SQL_TIMEOUT_SECONDS:10}
```

Examples use PostgreSQL and Hikari; the project needs the matching driver and infrastructure. With a different pool, do not copy the `hikari` block verbatim expecting it to apply.

Neither profile provides a fallback password. Values like `${DB_PASSWORD:password}` risk running an application with an unintended default secret and should not be policy for authenticated environments.

Activate profiles from the deployment environment, e.g., via `SPRING_PROFILES_ACTIVE=prod`. `application-prod.yml` remains part of source control if committed; the profile name does not make its contents secret.

## 4. Placeholders Are Input Contracts and Need Explicit Verification

Configuration:

```yaml
spring:
  datasource:
    password: ${DB_PASSWORD}
```

expresses the intent to take the password from the environment instead of providing a default. Still, check actual binding and initialization to know when the application detects a missing variable.

Depending on how properties are consumed, missing config can trigger placeholder resolution errors, connection errors, or surface late when the datasource is used. Do not rely solely on the absence of a fallback to assume every application fails at the exact same step.

If password authentication is required and you want an explicit startup check, you can add a small validation bean:

```java
package com.example.catalog.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class DatabaseSecretValidation {
    public DatabaseSecretValidation(
            @Value("${spring.datasource.password}") String password) {
        if (password.isBlank()) {
            throw new IllegalStateException(
                "Missing required datasource password"
            );
        }
    }
}
```

With standard `@Value` placeholder resolution, an unresolved required variable fails bean creation; the extra check rejects blank strings. The message does not contain the password itself.

This example applies to password-authenticated applications. If the system uses another mechanism such as managed identities or certificates, validate the required inputs of that mechanism rather than forcing an unused password.

Beyond config validation, have proper connectivity or readiness checks to confirm the datasource can actually reach the database. Do not print secrets to logs to prove they were supplied.

## 5. Supplying Environment Variables at Runtime

The deployment platform or secret management tool can pass these values to the process:

```text
SPRING_PROFILES_ACTIVE
DB_URL
DB_USERNAME
DB_PASSWORD
DB_POOL_SIZE
SQL_TIMEOUT_SECONDS
```

Another option is using property names directly in Spring Boot's environment variable format, such as `SPRING_DATASOURCE_PASSWORD`. Choose one consistent contract so operators know which names to provide and where they are consumed.

Environment variables keep literals out of source, yet they are not an access-controlled secret vault on their own. Diagnostic tools, privileged processes, or CI configs can read or display them. Review how your platform injects, restricts, and masks them in logs.

Do not pass literal passwords on the command line just for convenience:

```text
--spring.datasource.password=SECRET_VALUE
```

That can leak secrets into shell history, process argument lists, or launch logs. Use secret injection mechanisms supported by the environment.

## 6. Entering Passwords Locally Without Command-Line Literals

In a PowerShell development session, you can prompt interactively and pass the value only to the child process:

```powershell
$env:SPRING_PROFILES_ACTIVE = 'dev'
$env:DB_URL = 'jdbc:postgresql://localhost:5432/catalog_dev'
$env:DB_USERNAME = 'catalog_dev'

$localDbSecret = Read-Host 'Database password' -AsSecureString
$env:DB_PASSWORD = [System.Net.NetworkCredential]::new(
    '', $localDbSecret
).Password

try {
    java -jar target/catalog-service.jar
}
finally {
    Remove-Item Env:DB_PASSWORD -ErrorAction SilentlyContinue
    $localDbSecret.Dispose()
}
```

Replace the JAR name with the actual artifact. This avoids writing a literal password into the command string, though once converted to an environment variable, it is still a string read by the application process. Do not treat `SecureString` at input time as a guarantee that no plaintext exists in memory throughout execution.

Avoid setting permanent user-wide or machine-wide environment variables just to test an application. Keep secret exposure scoped to the development session or project runner.

## 7. `.env` Files Are Not Automatically Loaded by Spring Boot

A file such as:

```text
.env
```

may be read by Docker Compose, an IDE, scripts, or a separate library and exported as environment variables. However, merely creating a `.env` file alongside the project does not mean Spring Boot reads it by default.

Know which component performs the loading step. Without that component, the application can still fail reporting missing `DB_PASSWORD` even while `.env` exists.

You can commit a template file containing no real secrets:

```dotenv
SPRING_PROFILES_ACTIVE=dev
DB_URL=jdbc:postgresql://localhost:5432/catalog_dev
DB_USERNAME=catalog_dev
DB_PASSWORD=
```

The template only documents required variable names. Never use a real password or an active shared account as an "example."

If using a local file holding secrets, exclude it properly from version control and restrict read permissions. Note that `.gitignore` does not erase previously committed data and does not stop a file from entering an artifact via another packaging rule.

## 8. Supplying Secrets via Mounted Files and configtree

In Spring Boot versions supporting Config Data/config trees, the platform can mount secrets as individual files.

Example runtime directory:

```text
/run/secrets/
  spring.datasource.password
```

The file content is the platform-supplied password, absent from the repository or application image.

Illustrative configuration:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
```

In this model, key `spring.datasource.password` is supplied by the filename inside the config tree. Do not also declare `password: ${DB_PASSWORD}` for the same example if the goal is reading the value from the file.

The `optional:` prefix can be used when a location is genuinely allowed to be absent. If the secret is mandatory in production, do not add `optional:` just to let the app ignore missing mounts. Successfully importing a directory also does not prove every required file exists and has valid contents; still validate inputs and connections.

The application needs file read permissions, while the platform manages ownership and proper mounts. Never copy secret files into the image just to make the path exist.

## 9. External Configuration and Secret Managers

Applications can receive configuration outside the JAR via Spring Boot external configuration or platform secret manager integrations. Clarify:

- Which source supplies each key.
- Which source takes precedence when multiple values exist.
- How authentication to the secret manager works.
- How to handle unavailable secrets or access denials.
- How updates work when secrets are rotated.

Avoid creating a bootstrap loop where reading the secret manager requires embedding a fixed secret in source code. When the platform offers workload identity or equivalent authorization mechanisms, follow the environment's design.

A configuration file outside the repository can still contain secrets and still requires protection. "Externalized" only means not hardcoded in the artifact; it does not automatically provide access control, auditing, or encryption.

Do not add a dedicated secret-manager library if the platform already injects values cleanly via files or environment variables. Pick one clear delivery path and avoid multiple mechanisms overriding one password without clarity on the final source.

## 10. Precedence Order Can Cause the App to Use the Wrong Value

Spring Boot reads many property sources: config files, profiles, external configs, environment variables, system properties, and command-line arguments. Higher-precedence sources can override values from packaged files.

When an application connects to the wrong target, do not just open `application-prod.yml` and assume the configuration is right. Check:

1. Which profiles are actually active.
2. Any imported or additional config locations.
3. Relevant environment variables and launch arguments.
4. Any datasource configuration constructed manually in application code.
5. Which datasource the factory/mappers actually use.

Do not dump the entire `Environment`, system properties, or datasource configuration to logs to locate the source. Use controlled diagnostics and print only necessary non-sensitive fields.

Also review management endpoints such as environment or configuration properties for your actual Boot version and config. Do not assume every custom key name is fully sanitized just because a sanitization mechanism exists.

## 11. MyBatis Is Not the Place to Store Datasource Credentials

In Spring Boot, URL, username, and password are normally supplied to `DataSource`. MyBatis receives the datasource through the factory.

Never place passwords inside:

- Mapper XML.
- Dynamic SQL.
- `@Select`, `@Update`, or SQL provider annotations.
- `configuration-properties` merely to disguise them under another name.
- Java constants or custom connection-opening helper classes.

`mybatis.configuration-properties` provides variables for MyBatis, not a secret vault, and has no special protection for credentials. If a secret variable is interpolated into SQL or logged during config inspection, exposure widens further.

With multiple datasources, externalize each credential set and bind mappers/factories to their respective resources. Do not share a single high-privilege account across all datasources just to reduce configuration variables.

## 12. SQL and Parameter Logs Can Leak Sensitive Data

Even when datasource passwords are supplied safely, application logs can still contain sensitive query data:

```text
emails, phone numbers, business tokens, personal content,
connection strings with credentials, payloads persisted to the database
```

Do not enable verbose SQL/parameter logging across all environments without reviewing what gets logged. MyBatis and datasource proxies can log at different layers; disabling one logger may not stop every parameter-logging path.

Pick log levels based on observability needs. For temporary diagnostics, limit scope, duration, and log access. Mask secrets at the log-producing source where appropriate rather than relying solely on log collectors to catch everything.

Secret validation error messages should only state that a value is missing or invalid, never echoing the actual value into exception messages.

## 13. CI/CD and Artifacts Follow the Same Principle

In pipelines:

- Supply secrets from CI secrets or the deployment environment.
- Scope secret access to only the jobs and environments that need them.
- Avoid printing all variables or enabling shell tracing where secrets might be exposed.
- Never write rendered secrets to files and publish them as public artifacts.
- Verify released images, JARs, and config files do not embed real credentials.

Use dedicated test data and accounts for integration tests. Do not require tests to use production passwords from developer machines by default.

If a pipeline creates a temporary config file with secrets, manage its lifecycle, read permissions, and publication boundaries. Deleting a temporary file afterward does not erase copies already uploaded or logged earlier.

## 14. Testing Environment-Specific Configuration

Valuable test cases:

| Scenario | What to verify |
|---|---|
| Run dev with supplied inputs | Datasource and mappers work without editing source |
| Missing required secret | Application fails clearly per policy instead of using a default password |
| Blank or invalid secret | Caught by input/connection check without leaking value in errors |
| Run prod from packaged artifact | Loads intended external config and profile |
| Missing configtree mount or file | Does not silently skip mandatory inputs |
| Two environments using the same JAR | Differ by datasource config, not different mapper logic from separate builds |
| Multiple datasources | Mappers bind to the right credentials and transaction manager |
| Logs/management endpoints | Do not expose secrets via normal observability channels |

Tests can override URL, username, and password with test database values. When using ephemeral test databases, supply only that test instance's credentials and never commit non-test secrets.

Beyond starting the context, run a mapper query or small transaction against fixture data to confirm the right datasource is used. Config verification is not merely checking whether YAML parses.

## 15. Secret Rotation and Handling Previously Committed Values

Changing a file or environment variable does not guarantee an active connection pool immediately adopts the new credential on all connections. Understand datasource lifecycles and your platform's refresh/restart mechanisms, then test the appropriate rotation workflow.

If a real password was ever committed, the first step is revoking or rotating that credential through your system's process. Deleting a line from the current version does not remove the old credential from history, clones, logs, or released artifacts.

Repository history cleanup should be coordinated when needed; it does not replace secret rotation. An exposed value must not continue to be trusted simply because the current file looks clean.

## 16. A Maintainable Structure

Source code should describe which keys the application requires, permissible operational defaults, and how configuration is loaded. The runtime environment supplies actual values and manages secret access. MyBatis consumes the Spring-configured datasource, while mappers hold only SQL and mappings.

An environment-based configuration meets expectations when the same artifact runs with external inputs, missing secrets fail clearly, and secrets never appear unintentionally in source, artifacts, or logs. Keeping the delivery path short and explainable helps both development and operations keep control over the application.