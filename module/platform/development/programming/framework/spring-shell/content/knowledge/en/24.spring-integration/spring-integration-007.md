# Selecting the Target Environment Using Verifiable Configuration

A deployment, synchronization, or system administration CLI typically runs across multiple environments: local, staging, and production. If target URLs, accounts, or environment names are hard-coded and scattered across commands, operators cannot easily tell which system a command will affect. One wrong choice could send test data into production or vice versa.

Spring Boot provides externalized configuration and profiles to separate configuration from source code. ConfigurationProperties groups related values into a structured type; Bean Validation can reject missing or conflicting configuration right at application startup. Spring Shell can display the active target and provide a command to verify connectivity before performing operations.

## 1. Clearly defining the target of an execution

A target is the destination a command will call or modify. A target typically consists of:

| Attribute | Meaning | Example |
| --- | --- | --- |
| Environment | Environment tier | STAGING |
| Base URI | Root API address | https://api.staging.example.test |
| Account ID | Target account or tenant | staging-account |
| Project ID | Target project or workspace | orders-staging |

In this lesson, each CLI process uses a single target configured at startup. The operator selects a profile, the application binds the target properties, validates them, and only then allows commands to use them. This ensures all commands in the same process share one unambiguous target.

If your product needs to switch between multiple targets within a single session, use a named target catalog and a --target option to choose an entry from the catalog. Do not mutate spring.profiles.active between commands to simulate switching environments; profiles exist to configure the ApplicationContext at startup.

## 2. Separating configuration with Spring Profiles

Spring Boot supports profile-specific configuration files following the application-{profile}.yml convention. The application.yml file holds shared settings; profile files hold environment-specific values.

Example structure:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-production.yml
```

The application.yml file can enforce a policy that does not pick a default environment automatically:

```yaml
spring:
  profiles:
    default: none
```

When no profile is activated, no target is configured and validation causes startup to fail. This prevents a CLI invocation from silently using a default target without the operator realizing it.

The application-staging.yml file:

```yaml
deployment:
  target:
    environment: STAGING
    base-uri: https://api.staging.example.test
    account-id: staging-account
```

The application-local.yml file:

```yaml
deployment:
  target:
    environment: LOCAL
    base-uri: https://api.local.example.test
    account-id: local-account
```

The application-production.yml file:

```yaml
deployment:
  target:
    environment: PRODUCTION
    base-uri: https://api.production.example.test
    account-id: production-account
```

The .example.test hostnames are illustrative addresses for documentation only; replace them with hostnames approved by your organization.

## 3. Activating a profile when running the CLI

Profiles can be activated via the spring.profiles.active property. For CLI applications, environment variables are a clear way to select configuration before the process starts:

Linux/macOS:

```bash
SPRING_PROFILES_ACTIVE=staging java -jar app.jar
```

PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "staging"
java -jar app.jar
```

Spring Boot also supports activating multiple profiles, such as staging,metrics. If multiple profiles define the same property, profile order determines the final value: a profile processed later can override earlier values. Therefore, use multiple profiles only for intentional configuration groupings, such as an environment profile and a metrics-enabling profile.

spring.profiles.active and spring.profiles.default must be set in non-profile-specific configuration documents. Do not put them inside application-staging.yml or application-production.yml; Spring Boot does not allow activating profiles from a document that is only loaded once a profile is already active. <Link url="https://docs.spring.io/spring-boot/3.4/reference/features/profiles.html" title="Profiles — Spring Boot 3.4"/>.

## 4. Understanding configuration precedence

Spring Boot has multiple configuration sources. Values from a higher-precedence source can override values from a lower-precedence source.

Common sources, in ascending order of precedence:

| Source | Example |
| --- | --- |
| Application default properties | SpringApplication.setDefaultProperties(...) |
| Configuration file inside JAR | application.yml |
| Profile-specific file inside JAR | application-staging.yml |
| Configuration file outside JAR | ./config/application.yml |
| Profile-specific file outside JAR | ./config/application-staging.yml |
| OS environment variables | DEPLOYMENT_TARGET_BASEURI |
| Java system properties | -Ddeployment.target.environment=STAGING |
| Spring Boot command-line properties | --deployment.target.environment=STAGING |

Command-line properties take precedence over configuration files. This is convenient for one-off test runs, but it also means the active target values can differ from the YAML file an operator just inspected. Always verify the target after Spring binds configuration rather than merely reading one file. <Link url="https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html" title="Externalized Configuration — Spring Boot 3.4"/>.

Arguments like --deployment.target... in the table are properties passed at JVM startup. Once Spring Shell has opened its prompt, only options declared by the current command apply; typing a Spring Boot property at the prompt does not alter the Environment or profiles of the running process.

Environment variable names typically convert dots to underscores and use uppercase. For example, deployment.target.base-uri can be passed as DEPLOYMENT_TARGET_BASEURI under Spring Boot's relaxed binding rules. Verify the property name mapping rules for specific keys and test them in your actual deployment environment.

## 5. Grouping target settings into a typed object with ConfigurationProperties

Do not scatter multiple Value annotations for individual target properties. Use ConfigurationProperties to group related values into a strongly typed object.

First, define an environment enum:

```java
public enum TargetEnvironment {
    LOCAL,
    STAGING,
    PRODUCTION
}
```

Next, define the configuration record:

```java
import java.net.URI;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "deployment.target")
@Validated
public record DeploymentTargetProperties(
        @NotNull TargetEnvironment environment,
        @NotNull URI baseUri,
        @NotBlank String accountId) {

    @AssertTrue(message = "base-uri does not match the selected environment")
    public boolean isEndpointAllowedForEnvironment() {
        if (environment == null || baseUri == null || baseUri.getHost() == null) {
            return false;
        }

        String expectedHost = switch (environment) {
            case LOCAL -> "api.local.example.test";
            case STAGING -> "api.staging.example.test";
            case PRODUCTION -> "api.production.example.test";
        };

        return "https".equalsIgnoreCase(baseUri.getScheme())
                && expectedHost.equalsIgnoreCase(baseUri.getHost())
                && baseUri.getUserInfo() == null
                && baseUri.getQuery() == null
                && baseUri.getFragment() == null;
    }
}
```

The example uses NotNull and NotBlank to validate required fields. The isEndpointAllowedForEnvironment method validates the relationship between environment and hostname. As a result, a configuration pairing STAGING with a production hostname is rejected.

This is an illustrative allow-list. In real systems, retrieve the allowed hostnames from managed configuration or a trusted registry; never allow operators to supply an arbitrary URI and treat it as a valid target.

## 6. Registering ConfigurationProperties

You can place ConfigurationPropertiesScan on the application class so Spring Boot discovers configuration classes in the application's packages:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class SpringShellApplication {

    public static void main(String[] args) {
        SpringApplication.run(SpringShellApplication.class, args);
    }
}
```

If not using scanning, register the class with EnableConfigurationProperties(DeploymentTargetProperties.class) on a Configuration class.

Spring Boot binds values from Environment into the typed object. When Validated and a Jakarta Bean Validation implementation are on the classpath, constraints are checked when the configuration object is created. For nested structures, mark fields with Valid so validation cascades into child objects. <Link url="https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.validation" title="ConfigurationProperties Validation — Spring Boot 3.4"/>.

With Maven and Spring Boot dependency management, add the validation starter to include a Jakarta Bean Validation implementation:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Without a validation implementation on the classpath, constraint annotations will not be enforced as expected.

## 7. Startup validation vs. pre-operation verification

The two checks serve different purposes:

| Timing | What is checked | Example |
| --- | --- | --- |
| When binding configuration | Structure and consistency of the target | Valid environment, URI uses an allowed hostname |
| Before executing command | Target is reachable and user is authorized | Account is active, project is permitted for deployment |

Startup validation prevents the application from running with missing or conflicting configuration. It does not prove the remote API is reachable or that the user has permission to perform the action.

For example, a URI may be structurally valid while DNS fails to resolve, the TLS certificate has expired, or the remote service is in maintenance. A target verify command should perform a read-only check to confirm live connectivity.

## 8. Displaying the active target in Spring Shell

Operators should have a way to inspect the target the application has bound. The command should display only non-sensitive information:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class TargetCommands {

    private final DeploymentTargetProperties target;
    private final TargetConnectionVerifier targetConnectionVerifier;

    public TargetCommands(
            DeploymentTargetProperties target,
            TargetConnectionVerifier targetConnectionVerifier) {
        this.target = target;
        this.targetConnectionVerifier = targetConnectionVerifier;
    }

    @ShellMethod(key = "target show", value = "Show the current target environment")
    public String showTarget() {
        return """
                Environment: %s
                Endpoint: %s
                Account: %s
                """.formatted(
                target.environment(),
                target.baseUri().getHost(),
                target.accountId());
    }
}
```

Print only the hostname instead of the full URI if the URI could contain sensitive path segments. Never print passwords, access tokens, API keys, or authorization headers. target show lets operators verify the active target before running data-mutating commands.

## 9. Verifying connectivity before operating

If the target API exposes a read-only health endpoint and access to that endpoint is permitted, you can use RestClient to check it:

```java
import java.net.URI;

import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class TargetConnectionVerifier {

    private final RestClient restClient;
    private final DeploymentTargetProperties target;

    public TargetConnectionVerifier(
            RestClient.Builder restClientBuilder,
            DeploymentTargetProperties target) {
        this.restClient = restClientBuilder.build();
        this.target = target;
    }

    public void verify() {
        URI healthUri = target.baseUri().resolve("/actuator/health");
        restClient.get()
                .uri(healthUri)
                .retrieve()
                .toBodilessEntity();
    }
}
```

RestClient.Builder is auto-configured by Spring Boot when Spring Web is on the classpath, such as via spring-boot-starter-web. This example assumes the target service exposes /actuator/health and allows the CLI to call it. If your system uses a custom health endpoint or different authentication mechanism, substitute the appropriate client and probe.

Wire the verifier into a command:

```java
@ShellMethod(key = "target verify", value = "Verify connectivity to the target environment")
public String verifyTarget() {
    targetConnectionVerifier.verify();
    return "Connected to " + target.baseUri().getHost();
}
```

If the probe fails, the command must report an error and halt before any write operation. Never turn a connection failure into a success message or silently fall back to another endpoint.

## 10. Profiles select configuration, not authorization

Profiles determine which group of beans and settings are loaded. For example, a production adapter might only be registered when the production profile is active:

```java
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("production")
public class ProductionDeploymentAdapter implements DeploymentAdapter {
    // Production implementation.
}
```

Profiles are not an authorization mechanism. Someone able to set SPRING_PROFILES_ACTIVE=production is not necessarily authorized to deploy to production. The service executing the operation must still verify identity, permissions on the account/project, and approval policies.

Similarly, an allow-listed hostname only confirms that configuration points to a known endpoint. It does not replace TLS verification, credential management, or authorization checks on the target system.

## 11. Single target per process vs. multi-target catalog

**One target per process** works well for environment-scoped operational CLIs. A profile selects one configuration, and every command in the process shares the same DeploymentTargetProperties. This is easy to verify and reduces mistakes in multi-step scripts.

If you need to operate across multiple targets within a single session, model them as a map:

```yaml
deployment:
  targets:
    staging:
      base-uri: https://api.staging.example.test
      account-id: staging-account
    production:
      base-uri: https://api.production.example.test
      account-id: production-account
```

The command accepts --target staging, looks up the key in the catalog, and validates the endpoint before constructing a client. If the key does not exist, the command must stop with a clear error. Never accept an arbitrary user URI when only an approved target list is permitted.

Both models can coexist, but pick one consistently per workflow. Never use profiles to dynamically switch targets between commands inside the same ApplicationContext.

## 12. Verifying the resolved configuration

When a target has unexpected values, check which source overrode the initial value. Spring Boot Actuator provides the env and configprops endpoints to diagnose Environment and ConfigurationProperties beans. These endpoints can expose sensitive details, so enable and restrict access to them only in appropriate operational environments.

A preflight procedure might include:

1. Confirm the active profile.
2. Run target show to inspect environment, hostname, and account.
3. Confirm the hostname matches the environment.
4. Run target verify for a read-only connectivity check.
5. Confirm the target project/account and operator permissions.
6. Only then run data-modifying commands.

For high-impact commands, redisplay the target in the confirmation step before execution. If the target is ambiguous or fails validation, abort the operation.

## 13. Protecting secrets in configuration

Never commit passwords, tokens, private keys, or client secrets into application-production.yml. Use a secret manager, environment variables, or the deployment platform's credential provider. Bind only necessary values into services; never print them in target show, exception messages, or logs.

URIs can also contain user-info or query strings. The example rejects URIs containing user-info, queries, and fragments. When displaying a target, prefer getHost() or a registered target label instead of printing the entire URI.

## 14. Testing configuration and target selection

Tests should cover valid configuration, missing configuration, and conflicting configuration.

Testing valid configuration with a profile:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("staging")
class DeploymentTargetPropertiesTest {

    @Autowired
    DeploymentTargetProperties target;

    @Test
    void loadsStagingTarget() {
        assertThat(target.environment()).isEqualTo(TargetEnvironment.STAGING);
        assertThat(target.baseUri().getHost())
                .isEqualTo("api.staging.example.test");
    }
}
```

For invalid configuration, you can use ApplicationContextRunner to verify the context fails to start:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.context.ConfigurationPropertiesAutoConfiguration;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

class InvalidTargetConfigurationTest {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withConfiguration(AutoConfigurations.of(
                            ConfigurationPropertiesAutoConfiguration.class,
                            ValidationAutoConfiguration.class))
                    .withUserConfiguration(TestConfig.class)
                    .withPropertyValues(
                            "deployment.target.environment=STAGING",
                            "deployment.target.base-uri=https://api.production.example.test",
                            "deployment.target.account-id=test-account");

    @Test
    void rejectsEndpointThatDoesNotMatchEnvironment() {
        contextRunner.run(context -> assertThat(context).hasFailed());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(DeploymentTargetProperties.class)
    static class TestConfig {
    }
}
```

Additional tests:

- No active profile and missing target must prevent application startup.
- Non-HTTPS URIs or hostnames outside the allow-list must be rejected.
- Command-line properties overriding a profile must be reflected in target show.
- Probe failure must stop deployment commands from proceeding.
- Unauthorized users must be rejected even when the target is valid.
- Logs and output must not contain credentials.

## 15. Common mistakes

| Symptom | Cause | Solution |
| --- | --- | --- |
| Application uses the wrong default environment | Default profile or shared file contains an unwanted target | Remove default target and require an explicit profile |
| Profile selected yet target does not change | application-{profile} file misnamed or outside config locations | Check profile name and file locations |
| spring.profiles.active has no effect | Placed inside a profile-specific file | Set via environment variable, system property, or non-profile document |
| Displayed target differs from YAML | Overridden by environment variable or command-line property | Check property sources and run target show |
| Environment is staging yet URL is production | Configuration was partially overridden | Use cross-field validation and an allow-list |
| Application starts yet API is unreachable | Validation only checks configuration shape | Run target verify and handle connectivity failures |
| User selects production without authorization | Confused profiles with authorization | Check permissions in the service and target system |
| Secrets appear in logs | Printed full URI or raw configuration | Display only labels/hostnames and mask sensitive data |

## 16. Comprehensive hands-on exercise

Build a deployment management CLI with three environments:

1. Create application.yml along with application-local.yml, application-staging.yml, and application-production.yml.
2. Set the default profile to none so operators must choose an environment.
3. Create the TargetEnvironment enum and DeploymentTargetProperties using ConfigurationProperties.
4. Enable validation with Validated, Jakarta constraints, and environment-hostname matching checks.
5. Register properties using ConfigurationPropertiesScan.
6. Create a target show command to display the active target without exposing secrets.
7. Create a target verify command using a read-only probe against the configured endpoint.
8. In the deployment service, verify account/project permissions before performing write operations.
9. Try overriding base-uri via an environment variable or command-line property; verify conflicting configuration is rejected.
10. Write tests for valid profiles, invalid targets, probe failures, and insufficient permissions.

## 17. Completion criteria

| Competency | Criterion |
| --- | --- |
| Profiles | Select the right configuration file by profile and understand active/default rules |
| Property precedence | Understand that environment variables and command-line properties can override files |
| Type-safe config | Group target settings using ConfigurationProperties |
| Startup validation | Reject missing, mistyped, or conflicting configuration |
| Target visibility | Display accurate active environment, hostname, and account |
| Connectivity | Verify connectivity with a read-only probe |
| Security | Never treat profiles or allow-lists as authorization |
| Secrets | Never store or print credentials in configuration/logs |
| Multiple targets | Know when to use one target per process vs. a catalog |
| Testing | Test profiles, overrides, invalid targets, and access control |

## References

- [Spring Boot 3.4 — Profiles](https://docs.spring.io/spring-boot/3.4/reference/features/profiles.html)
- [Spring Boot 3.4 — Externalized Configuration](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html)
- [Spring Boot 3.4 — ConfigurationProperties Validation](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.validation)
- [Spring Framework — Environment Abstraction](https://docs.spring.io/spring-framework/reference/core/beans/environment.html)
- [Spring Boot 3.4 — RestClient](https://docs.spring.io/spring-boot/3.4/reference/io/rest-client.html)
