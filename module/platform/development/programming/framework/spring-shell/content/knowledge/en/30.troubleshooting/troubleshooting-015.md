# Isolating Failures with Versions, Effective Configuration, and Minimal Reproducible Examples

When a Spring Shell command works on one machine yet fails on another, or fails only under a specific profile or launcher, reading `application.yml` alone is rarely enough to find the root cause. The application may be running a different dependency version, loading an external config file, receiving an environment override, or selecting a different shell runner than expected.

An effective way to diagnose is narrowing three factors in order: verify the exact runtime versions and launch setup; identify the effective configuration values and their property sources; and then build the smallest reproducible example that still triggers the failure. Change only one variable per run so you know what makes the error appear or vanish.

## 1. Record the Symptom Before Changing Configuration

Describe the failure using verifiable facts:

- Which command was invoked and what was the exact command line?
- Where do expected and actual outcomes differ?
- Does the failure occur at startup, command registration, input parsing, or execution?
- Is the application running interactively, non-interactively, or from a script?
- Does the failure occur across all profiles, or only in `dev`, `test`, `staging`, or `prod`?
- Does the failure depend on working directory, environment variables, launcher, OS, or JDK?
- When did the command last work and what changed most recently?

Separate configuration issues from logic bugs with a concrete example. For instance, `report export` always hits the sandbox endpoint even though the production profile is enabled; or a command disappears when launched as a service yet appears when launched from the IDE.

Do not change multiple properties at once before recording the baseline state. If you simultaneously change profile, config location, dependencies, and runner mode, you cannot tell which change fixed the issue.

## 2. Identify the Exact Runtime Versions

Version strings in `pom.xml` or `build.gradle` only show what was declared. Dependency management, version catalogs, and transitive dependencies can make runtime resolve a different version.

Record at minimum:

| Component | What to Record |
|---|---|
| Java runtime | Vendor, version, and JVM architecture |
| Spring Boot | Actually resolved version |
| Spring Framework | Actually resolved version |
| Spring Shell | Actually resolved version |
| JLine | Actually resolved version if using interactive terminals |
| Build tool | Maven/Gradle wrapper and version |
| Artifact | Running JAR, build timestamp, and corresponding commit |
| Operating system | OS, architecture, and launch method |

Get Java info:

```bash
java -version
```

Check Spring Shell dependencies with Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
./mvnw dependency:tree -Dincludes=org.springframework.boot
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency spring-shell --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-boot --configuration runtimeClasspath
```

On Windows PowerShell, substitute `.\mvnw.cmd` for `./mvnw` and `.\gradlew.bat` for `./gradlew` according to your project wrappers.

Cross-check resolved versions against Spring Shell compatibility requirements. For example, Spring Shell 4.x pairs with Spring Boot 4/Spring Framework 7; 3.x projects follow a different compatibility matrix. Never conclude the bug is in command code before confirming the runtime classpath does not mix major versions.

Whenever possible, record both the version printed in startup logs and the version in the dependency tree. A stale JAR launched from another directory may not be the artifact you just built.

## 3. Record Launch Invocation and Working Directory

Two launches of the exact same JAR can receive different configuration due to working directory, environment variables, JVM arguments, or launchers.

Record:

- Full command used to launch the JAR or executable.
- Current working directory at launch time.
- JVM arguments starting with `-D`.
- Spring Boot arguments starting with `--`.
- Environment variables related to `SPRING_` and your application's config prefixes.
- Active profiles.
- External config files, volume mounts, or imported secret/config trees.
- Selected shell mode and runner.

Check working directory:

```bash
pwd
```

PowerShell:

```powershell
Get-Location
```

Spring Boot searches for external config files outside the JAR at default locations relative to the current working directory. Therefore, launching from an IDE, terminal, systemd, or CI runner can load different `application.yml` files even for the exact same JAR.

Never post full environment dumps or JVM arguments to an issue tracker if they contain passwords, tokens, private keys, or credentialed URLs. Collect only relevant keys and redact sensitive values.

## 4. Distinguish Config Files from Effective Configuration

`application.yml` is only one configuration source. Spring Boot merges multiple `PropertySource` instances into `Environment`; higher-precedence sources override values from lower-precedence ones.

Common sources, ordered from lowest to highest precedence:

| Order | Source | Example |
|---:|---|---|
| 1 | Default properties | `SpringApplication.setDefaultProperties(...)` |
| 2 | `@PropertySource` | Property files declared on configuration classes |
| 3 | Config data | `application.yml`, profile files, and imported files |
| 4 | Random property source | `random.*` keys |
| 5 | OS environment variables | `APP_REMOTE_URL`, `SPRING_PROFILES_ACTIVE` |
| 6 | JVM system properties | `-Dapp.remote-url=...` |
| 7 | JNDI/servlet properties | Values from an application server if applicable |
| 8 | `SPRING_APPLICATION_JSON` | Inline JSON config passed via environment |
| 9 | Command-line properties | `--app.remote-url=...` |
| 10 | Test property sources | `@SpringBootTest(properties=...)`, `@DynamicPropertySource`, `@TestPropertySource` |

This is a condensed list of sources common in CLI applications. Spring Boot may add others depending on the environment and test framework. When two sources define the same key, the higher-precedence source determines the bound value.

For example, `application.yml` contains:

```yaml
app:
  remote:
    base-url: https://sandbox.example.test
```

Yet the shell is launched with:

```bash
APP_REMOTE_BASEURL=https://api.example.com \
java -jar catalog-cli.jar
```

An environment variable can override config data values. Reading only the YAML file could mislead you into thinking the app calls sandbox when runtime actually calls the production endpoint.

A common pitfall: `@PropertySource` is added to `Environment` during context refresh. That is too late to configure properties read before refresh, such as `logging.*` and `spring.main.*`. Place bootstrap properties in environment variables, system properties, or command-line arguments.

## 5. Check File Loading Order and Profiles

Spring Boot searches for `application.properties`, `application.yaml`, or `application.yml` in default locations such as classpath root, classpath `/config`, the current directory, the `config/` directory, and immediate subdirectories of `config/`.

Within config data, files are typically evaluated in this order:

1. `application.yml` packaged inside the JAR.
2. `application-{profile}.yml` packaged inside the JAR.
3. `application.yml` outside the JAR.
4. `application-{profile}.yml` outside the JAR.

If both `application.properties` and `application.yml` exist in the same location, `.properties` takes precedence. When hunting unexpected values, inspect both formats rather than opening only YAML files.

Profile-specific files override non-profile files. When multiple profiles are active, later profiles can override earlier ones. For instance, `spring.profiles.active=prod,region-eu` lets `application-region-eu.yml` override matching values from `application-prod.yml`.

Confirm active profiles from startup logs or `Environment.getActiveProfiles()`. Never just see `application-prod.yml` in the repository and assume the `prod` profile is active.

### `spring.config.location` and `spring.config.additional-location`

These two properties behave differently:

- `spring.config.location` replaces the default search locations.
- `spring.config.additional-location` adds new locations alongside default ones; files in additional locations can override default files.

Example:

```bash
java \
  -Dspring.config.additional-location=file:./deploy-config/ \
  -Dspring.profiles.active=prod \
  -jar catalog-cli.jar
```

If you use `spring.config.location` and forget to include a needed default location, the application may skip the config file you expected it to read. `spring.config.name`, `spring.config.location`, and `spring.config.additional-location` are read very early; set them via environment variables, system properties, or command-line arguments before context initialization.

### Check `spring.config.import`

Configuration files can import additional files or config trees:

```yaml
spring:
  config:
    import: "optional:file:./local-overrides.yml"
```

Values from imported files can override values in the file declaring the import. When a property holds an unexpected value, trace the full import chain rather than checking only the root file.

## 6. Trace the Source of a Specific Property

Do not dump the entire `Environment`. Pick the suspect key and determine:

1. What is its current runtime value?
2. Which property source supplies that value?
3. Which file or line declared it if origin metadata is available?
4. Is a higher-precedence source overriding it?

In environments with Spring Boot Actuator, the `env` endpoint shows the property source and origin of a key; `configprops` shows values bound to `@ConfigurationProperties`. For example, the `env` endpoint can query a specific property such as `app.remote.base-url`.

Actuator helps only when the application exposes management endpoints. For CLIs without an HTTP management server, you can inspect `Environment` in a diagnostic command or integration test. Print only non-sensitive keys and never expose secret values.

The `/actuator/env`, `/actuator/configprops`, and `/actuator/conditions` endpoints can expose sensitive configuration or internal structure. They are sanitized by default in modern Boot releases; still keep endpoints behind authentication, expose them only where needed, and never enable `show-values=always` in production.

Example diagnostic component displaying only active profiles and safe properties:

```java
import java.util.Arrays;

import org.springframework.core.env.Environment;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class RuntimeDiagnostics {

    private final Environment environment;

    public RuntimeDiagnostics(Environment environment) {
        this.environment = environment;
    }

    @Command(name = "diagnostic runtime", description = "Show safe runtime settings")
    public String runtime() {
        return "profiles=" + Arrays.toString(environment.getActiveProfiles())
                + ", shellInteractive="
                + environment.getProperty("spring.shell.interactive.enabled")
                + ", configName="
                + environment.getProperty("spring.config.name", "application");
    }
}
```

This example uses Spring Shell 4's command annotation API. If your project is on 3.x, adjust imports and the command model for that version. Never include passwords, tokens, or secrets in diagnostic output.

## 7. Check Configuration Bound to `@ConfigurationProperties`

A property may exist in `Environment` yet the configuration object still receives the wrong value due to binding, prefix naming, data types, or validation.

Example strongly typed configuration:

```java
import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.remote")
public record RemoteProperties(
        @NotBlank String baseUrl,
        int timeoutSeconds) {
}
```

Check the following:

- Does the prefix in `@ConfigurationProperties` match the YAML?
- Does the property name follow relaxed binding rules?
- Can the value convert cleanly to the Java field type?
- Is a constructor or field default masking missing configuration?
- Are properties beans enabled via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`?
- Are `@Validated` and a validation provider present when enforcing constraints?
- Are lists, maps, or nested objects being overridden/merged according to binding rules?

When configuration is invalid, prefer failing fast with a clear message naming the property and constraint. Avoid letting an empty endpoint or `0` timeout travel deep into command execution before causing cryptic errors.

## 8. Check Bean Conditions and Auto-Configuration

If a bean or command appears only under one profile, inspect its bean creation conditions:

- `@Profile`.
- `@ConditionalOnProperty`.
- `@ConditionalOnClass` or `@ConditionalOnMissingClass`.
- `@ConditionalOnBean` or `@ConditionalOnMissingBean`.
- `@ConditionalOnResource`.
- Custom application or starter conditions.

Run Spring Boot with `--debug` to print the condition evaluation report:

```bash
java -jar catalog-cli.jar --debug
```

The report shows which auto-configurations matched, did not match, and why. Spring Boot's `--debug` flag does not set all loggers to DEBUG level.

With Actuator, the `conditions` endpoint shows conditions evaluated across configuration and auto-configuration classes. This is helpful when an auto-configured bean was not created.

If developing a custom auto-configuration or starter, you can use `ApplicationContextRunner` to test individual conditions under different properties or classpaths:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

import static org.assertj.core.api.Assertions.assertThat;

class FeatureAutoConfigurationTests {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withUserConfiguration(FeatureAutoConfiguration.class);

    @Test
    void createsFeatureWhenEnabled() {
        contextRunner.withPropertyValues("app.feature.enabled=true")
                .run(context -> assertThat(context)
                        .hasSingleBean(FeatureService.class));
    }

    @Test
    void backsOffWhenDisabled() {
        contextRunner.withPropertyValues("app.feature.enabled=false")
                .run(context -> assertThat(context)
                        .doesNotHaveBean(FeatureService.class));
    }
}
```

This isolates Spring Boot conditions without booting the full CLI, database, or terminal.

## 9. Check Spring Shell's Execution Mode Separately

Some bugs that look like command configuration issues are actually caused by a mismatch between the active runner mode and how the CLI is invoked.

In Spring Shell 4.0.4:

- Interactive mode is enabled by default, even when command-line arguments are passed.
- To run a command from process arguments, set `spring.shell.interactive.enabled=false`.
- When interactive mode is disabled, the shell switches to `NonInteractiveShellRunner`.
- When using the Spring Shell starter, interactive mode uses `JLineShellRunner`; when JLine is absent from the classpath, the shell falls back to `SystemShellRunner`.
- Each application context has a single `ShellRunner`.

Example running a non-interactive command:

```bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar catalog-cli.jar project list --format=json
```

PowerShell:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar .\catalog-cli.jar project list --format=json
```

If the application still opens a REPL instead of running the command from process arguments, check the effective value of `spring.shell.interactive.enabled`, the launcher, and active profiles. Do not assume command registration is broken when the runner simply has not switched to the expected mode.

Spring Shell has its own debug mode:

```yaml
spring:
  shell:
    debug:
      enabled: true
```

`spring.shell.debug.enabled=true` prints stack traces for command errors in interactive mode. It differs from Boot's `--debug`, which focuses on logging and the condition report.

## 10. Collect Targeted Logs

Do not enable TRACE across every package from the start. Enable logging for the exact layer under investigation:

| Target | How to Enable |
|---|---|
| Spring Boot condition report | `--debug` |
| Selected Spring/Boot loggers at TRACE | `--trace` |
| Trace loaded config files | `logging.level.org.springframework.boot.context.config=TRACE` |
| Command error stack traces in interactive shell | `spring.shell.debug.enabled=true` |
| Application loggers | `logging.level.com.acme=DEBUG` |

Example:

```bash
java -jar catalog-cli.jar \
  --debug \
  --logging.level.org.springframework.boot.context.config=TRACE
```

If you only need to see which config files were loaded, setting `org.springframework.boot.context.config` to TRACE is usually far more useful than enabling debug logs across all of Spring.

For startup failures, read the top of the log to inspect versions, active profiles, and config locations; then read the very first exception and its root cause. Long stack traces often wrap multiple exceptions, and the outermost exception is not always the original cause.

## 11. Build a Minimal Reproducible Example (MRE)

A minimal reproducible example must retain every condition needed for the bug to occur while stripping away unrelated parts. The goal is letting someone else run a single command and get a predictable result.

Keep:

1. One build file with exact dependency versions.
2. One application class and required Spring configuration.
3. The smallest command that still reproduces the bug.
4. A fake service or stub bean instead of real databases/APIs when not needed.
5. One config file and the exact profile triggering the issue.
6. One complete invocation command with working directory and runner mode.
7. Actual output and expected output.

Remove:

- Unrelated commands.
- Unnecessary modules.
- Production connections, real data, and secrets.
- Unrelated custom starters or auto-configurations.
- Profiles not involved in reproduction.
- Unnecessary build plugins or logging customizations.

Do not change versions or properties before proving the bug in the initial reproduction. Changing dependencies while constructing an MRE can accidentally erase the condition causing the failure.

## 12. Example Structure of a Small Reproduction Project

A minimal Spring Shell project may need only:

```text
shell-repro/
  pom.xml
  src/
    main/
      java/
        com/acme/repro/
          ReproApplication.java
          ProbeCommands.java
      resources/
        application.yml
        application-prod.yml
```

`ReproApplication`:

```java
package com.acme.repro;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ReproApplication {

    public static void main(String[] args) {
        SpringApplication.run(ReproApplication.class, args);
    }
}
```

`ProbeCommands`:

```java
package com.acme.repro;

import org.springframework.core.env.Environment;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProbeCommands {

    private final Environment environment;

    public ProbeCommands(Environment environment) {
        this.environment = environment;
    }

    @Command(name = "probe config", description = "Show the active diagnostic profile")
    public String config() {
        return "profile=" + String.join(",", environment.getActiveProfiles())
                + ", feature=" + environment.getProperty("app.feature.enabled")
                + ", shellInteractive="
                + environment.getProperty("spring.shell.interactive.enabled");
    }
}
```

`application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false

app:
  feature:
    enabled: false
```

`application-prod.yml`:

```yaml
app:
  feature:
    enabled: true
```

Test the profile:

```bash
SPRING_PROFILES_ACTIVE=prod java -jar target/shell-repro.jar probe config
```

Because we want the command to run from process arguments on Spring Shell 4, `spring.shell.interactive.enabled=false` is set in `application.yml`. The output reveals the active profile and effective properties. This example illustrates how to build a small observation point; substitute the exact command and properties failing in your real application.

## 13. Change One Variable at a Time

Once you have an MRE, run a controlled sequence of experiments:

| Run | Single Change | Question to Answer |
|---|---|---|
| A | Original config, default profile | Does the error appear? |
| B | Enable only the failing profile | Does the profile change the outcome? |
| C | Remove only the suspect environment variable | Was the override the cause? |
| D | Remove only the external config file | Does the bug depend on external files? |
| E | Switch only the runner mode | Is the bug specific to interactive/non-interactive mode? |
| F | Switch only the dependency to a known-good version | Is it a version regression? |

Record results after every run. When one change makes the bug disappear, re-run the baseline to confirm the bug returns; then re-apply the change to confirm the result is repeatable.

If multiple changes seem required together, keep narrowing until you identify the minimal set of conditions triggering the bug.

## 14. Compare Working and Failing Environments

Build a comparison table instead of sending two huge unannotated config files:

| Item | Working Machine | Failing Machine |
|---|---|---|
| Java | JDK/version | JDK/version |
| Spring Boot/Shell | Resolved versions | Resolved versions |
| Active profiles | `dev` | `prod` |
| Working directory | `./workspace` | `/opt/app` |
| External config | None | `/etc/catalog-cli/` |
| Environment override | None | `APP_FEATURE_ENABLED=false` |
| Runner mode | Interactive | Non-interactive |
| Command invocation | `project list` in REPL | Process arguments |
| Artifact | Latest build | JAR copied from a previous release |

Compare row by row and investigate only differences relevant to the symptom. If two environments share identical versions yet differ in active profiles and config locations, verify effective properties before inspecting application code.

## 15. Package Reproduction Details for Bug Reports

A helpful bug report should include:

- Java, Spring Boot, Spring Framework, and Spring Shell versions.
- Filtered dependency tree for relevant libraries.
- OS/architecture and build tool.
- Full launch command with secrets removed.
- Working directory and active profiles.
- Names/locations of loaded config files.
- Values and property sources for relevant non-sensitive properties.
- Logs from startup through the exception/root cause.
- Sanitized minimal source code and config files.
- Expected result, actual result, and reproduction steps.
- Results from single-variable isolation checks.

Never attach `.env` files, credentials, private keys, access tokens, database dumps, or unreviewed logs. Replace secrets with placeholders like `<REDACTED>` while keeping property names and structure intact so others can still reproduce binding.

## 16. Common Diagnostic Mistakes

| Symptom | Common Wrong Assumption | What to Check |
|---|---|---|
| YAML says `false` yet code receives `true` | Assuming YAML is the sole source | Check env vars, system properties, JSON, and CLI args |
| Works in IDE yet fails as a service | Assuming the same JAR always gets identical config | Compare working directory, env, JVM args, and external config |
| Right profile yet wrong endpoint | Assuming `application-prod.yml` always wins | Check external profile files, active profile order, and env overrides |
| Adding `spring.config.location` dropped properties | Assuming it only appends paths | Use `additional-location` to keep default locations |
| Command does not run when passing process args | Assuming Spring Shell switches to non-interactive automatically | Check `spring.shell.interactive.enabled=false` |
| Fails only when running a released JAR | Assuming the JAR is definitely up to date | Verify artifact path, checksum/build metadata, and dependency tree |
| Bean exists only in tests | Assuming test context matches production | Compare test properties, active profiles, `@DynamicPropertySource`, and component scan |
| Auto-configuration skips bean creation | Assuming having the dependency is enough | Inspect `--debug`, condition report, and `conditions` endpoint |
| Property is in Environment yet object receives another value | Assuming binding always succeeds | Check prefix, types, defaults, nested binding, and validation |
| Logs do not show config files | Only enabling root DEBUG | Enable TRACE on `org.springframework.boot.context.config` |
| Reproduction stopped failing | Changed multiple dependencies/configs while minimizing | Restore original versions and change one variable at a time |
| Reported bug cannot be reproduced by others | Missing invocation/profile/version details | Provide an MRE and full sanitized launch command |

## 17. Recommended Diagnostic Workflow

Follow these steps in order:

1. **Record the error.** Document the command, input, expected/actual behavior, and failure stage.
2. **Record versions.** Capture Java and resolved Spring Shell/Boot/Framework versions from the runtime dependency tree.
3. **Record invocation.** Capture working directory, process arguments, JVM arguments, and runner mode.
4. **Record profiles.** Confirm active profiles from logs or `Environment`.
5. **Find effective properties.** Pick relevant keys, check effective values, and trace overriding sources.
6. **Check config loading.** Audit external files, `spring.config.location`, `additional-location`, and imports.
7. **Check binding/conditions.** Verify `@ConfigurationProperties`, validation, and bean conditions.
8. **Enable targeted logs.** Use Boot `--debug`, config TRACE, or Spring Shell debug as appropriate.
9. **Build an MRE.** Keep exact dependencies, one command, one profile, and minimal configuration.
10. **Vary one factor at a time.** Log results to pinpoint the minimal failure condition.
11. **Re-verify.** Re-run both baseline and fixed builds to prove cause and effect.
12. **Package the report.** Share the MRE, versions, launch command, sanitized configs, and relevant logs.

## 18. Completion Checklist

- [ ] Recorded symptom, command, input, and expected/actual outcome.
- [ ] Confirmed Java and actually resolved dependency versions.
- [ ] Recorded artifact path, build details, and working directory.
- [ ] Recorded process arguments, JVM arguments, and relevant environment keys.
- [ ] Confirmed active profiles.
- [ ] Traced effective properties and their supplying/overriding sources.
- [ ] Checked external config locations and `spring.config.import`.
- [ ] Distinguished `spring.config.location` from `spring.config.additional-location`.
- [ ] Verified `@ConfigurationProperties` binding and validation.
- [ ] Checked the condition report if a bean or auto-configuration was skipped.
- [ ] Confirmed the Spring Shell runner mode.
- [ ] Enabled targeted loggers and captured the root cause.
- [ ] Created a minimal reproducible example with exact versions and configuration.
- [ ] Changed one variable at a time and recorded outcomes.
- [ ] Scrubbed secrets from logs, configs, and reproduction packages.
- [ ] Verified the failure reproduces on the baseline and disappears after the fix.

## References

1. [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) – `PropertySource` ordering, profile-specific files, external config locations, and imports.
2. [Spring Boot – Properties and Configuration](https://docs.spring.io/spring-boot/how-to/properties-and-configuration.html) – changing config locations and enabling TRACE for config loading.
3. [Spring Boot – Logging](https://docs.spring.io/spring-boot/reference/features/logging.html) – `--debug`, `--trace`, and per-package logger configuration.
4. [Spring Boot – SpringApplication](https://docs.spring.io/spring-boot/reference/features/spring-application.html) – `FailureAnalyzer` and condition reports on startup failure.
5. [Spring Boot – Creating Your Own Auto-configuration](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html) – condition annotations, `ApplicationContextRunner`, and `ConditionEvaluationReport`.
6. [Spring Boot Actuator – Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) – `env`, `configprops`, `conditions`, and securing endpoints.
7. [Spring Shell 4.0.4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html) – interactive/non-interactive modes, `ShellRunner`, and Spring Shell debug mode.
8. [Spring Shell – Releases](https://github.com/spring-projects/spring-shell/releases) – checking bug fixes and changes by specific release.

Isolate failures by verifying the running versions, tracing the actual effective configuration values, and keeping the smallest reproducible example possible. When each test changes only one variable, you learn precisely whether the issue depends on dependencies, profiles, property sources, runner mode, or command logic.
