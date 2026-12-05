# Adding Converters and Validation for Domain Data Types

A Spring Shell command typically receives data as strings, yet business logic should not handle everything as `String`. Project keys, release versions, customer IDs, or time ranges each have their own representation rules. Converting input strings into domain data types clarifies command signatures, reduces accidental argument mismatches, and centralizes formatting rules in one place.

In this practice exercise, we build a release-planning command. Users enter a project key such as `PRJ-0042` and a version such as `2.4.1`. Spring Shell converts these two strings into `ProjectKey` and `ReleaseVersion` using custom converters. Bean Validation checks additional input constraints at the command boundary, while the service protects business rules that must hold for every caller.

This lesson belongs to the **Integrated Shell Practice** chapter. It combines command annotations, Spring ConversionService, domain value objects, Jakarta Bean Validation, the service layer, and testing. The primary example uses Spring Shell 4.0.4; the end notes important differences in versions 4.0.2 and 4.0.3.

After this lesson, you can:

- Design value objects with clear invariants for domain data.
- Write `Converter<String, T>` to convert command tokens into domain types.
- Register converter beans in the Spring context and use them with command annotations.
- Distinguish conversion syntax errors from validation errors.
- Apply Bean Validation on command parameters using `@NotNull`, `@NotBlank`, `@Size`, and custom constraints.
- Place business rules in the service so every call path is protected.
- Test converters, validation, command binding, and services.
- Recognize the custom converter bug in Spring Shell 4.0.2 and its fix in 4.0.3.

## Practice Problem

We need the following command:

```text
release plan --project prj-0042 --version 2.4.1 --target staging --summary "Prepare April release"
```

The command must:

1. Normalize the project key to uppercase and verify the syntax `PRJ-` followed by four digits.
2. Parse the version string into three components: major, minor, and patch.
3. Reject the reserved project key `PRJ-0000`.
4. Require `target` to be `staging` or `production`.
5. Require summary to be non-blank and no longer than 80 characters.
6. Disallow releasing a major version `0` to production.

These rules belong to different layers. Conversion handles syntax and representation. Bean Validation checks command inputs. The service enforces business conditions before creating a release plan.

## Distinguishing Conversion and Validation

Conversion and validation happen close together, yet they answer two different questions:

| Stage | Question | Example | Result on Failure |
| --- | --- | --- | --- |
| Parsing/conversion | Can the string be represented as the target data type? | Can `prj-0042` be converted into `ProjectKey`? | Converter throws `IllegalArgumentException`; Spring reports a conversion error. |
| Command validation | Does the converted value satisfy command input rules? | Is `PRJ-0000` an allowed project key? | Bean Validation reports a constraint violation before the command executes. |
| Domain/business validation | Is the operation valid according to business state? | Can a major `0` version be released to production? | Service rejects the operation with a business error. |

For example, `PRJ-ABCD` has invalid project key syntax, so the converter rejects it. `PRJ-0000` has valid syntax, so conversion succeeds, but a custom constraint rejects it because it is a reserved key. Key `PRJ-0042` and version `0.8.0` pass both conversion and command validation, yet the service still rejects them if the target is production.

```mermaid
flowchart TD
    A["User-entered token"] --> B["Spring ConversionService"]
    B -->|"Cannot convert"| C["Conversion error"]
    B -->|"ProjectKey / ReleaseVersion"| D["Bean Validation on command parameters"]
    D -->|"Constraint violation"| E["Input error message"]
    D -->|"Valid"| F["Command method"]
    F --> G["ReleasePlanningService"]
    G -->|"Domain rule violation"| H["Business error"]
    G -->|"Valid"| I["Create release plan"]
```

Do not put database queries or access-control checks inside a converter. A converter should deterministically turn a string into a value. Checking whether data exists, project status, user permissions, or rules spanning multiple aggregates belongs in the service/domain layer.

## Required Dependencies

A Spring Boot 4.x application uses Spring Shell 4.x and requires Bean Validation. Add the validation starter to the application module:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Spring Boot's dependency management manages the version. For Spring Shell 3.3.x on Spring Boot 3.x, the starter has the same artifact ID; let the Spring Boot 3.x BOM manage compatible versions.

The validation starter provides the Bean Validation API and Hibernate Validator. Spring Shell integrates Bean Validation to enforce constraints on command parameters before invoking the method.

## Step 1: Create Domain Value Objects

`ProjectKey` is a project identifier. We want keys to always use the canonical format `PRJ-1234`, case-insensitive on input but stored internally in uppercase.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public record ProjectKey(String value) {

    private static final Pattern FORMAT = Pattern.compile("PRJ-[0-9]{4}");

    public ProjectKey {
        Objects.requireNonNull(value, "Project key must not be null");
        if (!FORMAT.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "Project key must follow the PRJ-1234 format");
        }
    }

    public static ProjectKey parse(String source) {
        String normalized = source.trim().toUpperCase(Locale.ROOT);
        return new ProjectKey(normalized);
    }

    @Override
    public String toString() {
        return value;
    }
}
```

The record's compact constructor protects the invariant so other code cannot create a malformed `ProjectKey` by calling `new ProjectKey(...)`. The `parse` factory normalizes input before creating the object. `toString()` returns the canonical representation so logs and error messages stay readable.

`ReleaseVersion` represents a version composed of three non-negative integers:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public record ReleaseVersion(int major, int minor, int patch) {

    private static final Pattern FORMAT =
        Pattern.compile("(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)");

    public ReleaseVersion {
        if (major < 0 || minor < 0 || patch < 0) {
            throw new IllegalArgumentException(
                "Version components must be non-negative");
        }
    }

    public static ReleaseVersion parse(String source) {
        Matcher matcher = FORMAT.matcher(source.trim());
        if (!matcher.matches()) {
            throw new IllegalArgumentException(
                "Version must follow major.minor.patch format, e.g. 2.4.1");
        }

        try {
            return new ReleaseVersion(
                Integer.parseInt(matcher.group(1)),
                Integer.parseInt(matcher.group(2)),
                Integer.parseInt(matcher.group(3)));
        }
        catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "Version component exceeds integer range", ex);
        }
    }

    @Override
    public String toString() {
        return major + "." + minor + "." + patch;
    }
}
```

Here we intentionally support only the `major.minor.patch` form. If a product needs prereleases like `2.4.1-rc.1` or build metadata like `2.4.1+build.7`, extend the parser to match the versioning convention the system actually uses. Do not silently accept a broader string format than the domain allows.

Value objects protect their core invariants themselves. Thus, even if an object is constructed from a REST API, batch job, or test without going through Spring Shell, it still cannot hold a malformed value.

## Step 2: Write Custom Converters

Spring Framework provides `Converter<S, T>` for type conversions with explicit source and target types. For `ProjectKey`, the source is `String` and the target is `ProjectKey`:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class StringToProjectKeyConverter
        implements Converter<String, ProjectKey> {

    @Override
    public ProjectKey convert(String source) {
        return ProjectKey.parse(source);
    }
}
```

The converter for `ReleaseVersion` is similar:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class StringToReleaseVersionConverter
        implements Converter<String, ReleaseVersion> {

    @Override
    public ReleaseVersion convert(String source) {
        return ReleaseVersion.parse(source);
    }
}
```

Spring Shell uses Spring's ConversionService to turn tokens into command parameter types. Starting with Spring Shell 4.0.3, converter beans in the application context are collected when the framework builds the default conversion service for annotation-based commands. Therefore, a `Converter<String, ProjectKey>` bean as shown above can be used directly by `@Command`.

Keep converters stateless and thread-safe. Spring Framework guarantees the source passed to `Converter.convert` is non-null; if the value is invalid, throw `IllegalArgumentException` with a specific message. Do not return `null` to indicate a malformed string, as that makes errors harder to diagnose and can turn into a null error downstream.

### When to Use Converter, ConverterFactory, or GenericConverter?

| SPI | Suitable Case | Example |
| --- | --- | --- |
| `Converter<S, T>` | One specific source/target type pair. | `String` to `ProjectKey`. |
| `ConverterFactory<S, R>` | Multiple target types in the same hierarchy. | `String` to subtypes of a domain identifier hierarchy. |
| `GenericConverter` | A single converter supporting multiple type pairs or needing `TypeDescriptor`. | Conversion depending on generic collections or annotation metadata. |

Prefer `Converter` for simple value objects. `GenericConverter` is more flexible but carries more responsibility; use it only when `Converter` or `ConverterFactory` is insufficient.

### Important Note on Spring Shell 4.0.2 and 4.0.3

Spring Shell 4.0.2 had a bug where custom `Converter` beans were not properly registered when commands were created from the `@Command` annotation. Programmatically registered commands did not suffer from the same issue. This bug was fixed in 4.0.3 via issue #1352/#1353.

In 4.0.3+, when no custom `ConfigurableConversionService` bean is present, `CommandFactoryBean` creates a `DefaultConversionService` and collects beans of type `Converter`, `GenericConverter`, and `ConverterFactory` from the application context. For lambda converters declared via `@Bean`, the framework inspects generic source/target types from the merged bean definition to register a typed converter.

If an application is on 4.0.2 and an annotated command throws `ConverterNotFoundException`, check the version before writing a workaround. Prefer upgrading to 4.0.3 or a newer patch. On the 4.0.4 line, still maintain a command integration test to verify the converter is actually used.

If you declare a custom `ConfigurableConversionService` yourself, you must register all required converters on that service. Avoid replacing the default conversion service just to add a single converter. Defining a bean named `conversionService` can also affect Spring Boot configuration-properties binding; if there is a reason to create a dedicated service for the shell, use a distinct bean name and test both context startup and command binding.

## Step 3: Create a Custom Bean Validation Constraint

The converter already guarantees project key syntax. We have another rule: `PRJ-0000` is a reserved key and must not be used for release planning. This is a validation policy, not conversion syntax.

Declare the `@ValidProjectKey` constraint:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Constraint(validatedBy = ProjectKeyValidator.class)
@Target({ElementType.PARAMETER, ElementType.FIELD, ElementType.ANNOTATION_TYPE})
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidProjectKey {

    String message() default "This project key is reserved and cannot be released";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
```

Write the validator:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class ProjectKeyValidator
        implements ConstraintValidator<ValidProjectKey, ProjectKey> {

    @Override
    public boolean isValid(
            ProjectKey value,
            ConstraintValidatorContext context) {
        // @NotNull handles the null case separately.
        return value == null || !value.value().equals("PRJ-0000");
    }
}
```

This validator is stateless and checks a deterministic rule from the value itself. `null` is treated as valid by this constraint so it can compose cleanly with `@NotNull`; each constraint stays responsible for one clear condition.

Do not use this custom constraint to query project state in a database if that state can change over time or depends on a transaction. For rules such as "project is active", "user has deployment permission", or "no active release is running", the service must query the authoritative data source and reject the operation when the condition fails.

## Step 4: Place Validation on Command Parameters

Spring Shell integrates Bean Validation. Constraints placed directly on command parameters are checked before the method executes.

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReleaseCommands {

    private final ReleasePlanningService releasePlanningService;

    public ReleaseCommands(ReleasePlanningService releasePlanningService) {
        this.releasePlanningService = releasePlanningService;
    }

    @Command(name = "release plan", description = "Create a release plan")
    public String plan(
            @Option(longName = "project", required = true)
            @NotNull
            @ValidProjectKey
            ProjectKey project,

            @Option(longName = "version", required = true)
            @NotNull
            ReleaseVersion version,

            @Option(longName = "target", required = true)
            @NotBlank
            @Pattern(regexp = "staging|production")
            String target,

            @Option(longName = "summary", required = true)
            @NotBlank
            @Size(max = 80)
            String summary) {

        return releasePlanningService.plan(project, version, target, summary);
    }
}
```

Each annotation layer has its own role:

- `required = true` makes the option mandatory in command syntax.
- `@NotNull` verifies the bound value is not null.
- `@ValidProjectKey` verifies the project key is not reserved.
- `@Pattern` restricts target to the two supported values.
- `@NotBlank` rejects empty or whitespace-only strings.
- `@Size(max = 80)` limits the length of summary.

Spring Shell displays constraint violations before invoking the command method. For instance, if summary exceeds 80 characters, the command does not call `ReleasePlanningService`. If the `--project` token has invalid syntax, conversion fails before Bean Validation can inspect `ProjectKey`.

### Distinguishing required and @NotNull

`required = true` belongs to the command parser: the user must supply the option. `@NotNull` belongs to Bean Validation: the bound value must not be null. Using both can clarify help documentation and validation, though they do not substitute for each other across all command registration styles.

## Step 5: Keep Business Rules in the Service

A CLI command is not the only caller of the service. A REST adapter, batch job, or test may invoke the same business operation. Therefore, the condition restricting production releases must live in the service/domain layer.

```java
import org.springframework.stereotype.Service;

@Service
public class ReleasePlanningService {

    public String plan(
            ProjectKey project,
            ReleaseVersion version,
            String target,
            String summary) {

        if ("production".equals(target) && version.major() == 0) {
            throw new IllegalArgumentException(
                "Cannot release a major 0 version to production");
        }

        // In a real application, save ReleasePlan via a repository after domain checks.
        return "Planned " + project
            + " version " + version
            + " for " + target
            + ": " + summary;
    }
}
```

This is a business rule. If it were checked only in the command, another caller could bypass it. The service should also perform state-dependent checks such as verifying the project exists, is active, the user is authorized, and no conflicting release plan exists.

If the service is invoked by multiple adapters, policies can be extracted into a domain service or dedicated validator. Regardless of placement, rules must be enforced along the authoritative business path, not only in the terminal interface.

## Step 6: Test Converters and Value Objects

Converters are small units that can be tested without starting Spring Shell:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class DomainConverterTests {

    private final StringToProjectKeyConverter projectKeyConverter =
        new StringToProjectKeyConverter();

    private final StringToReleaseVersionConverter versionConverter =
        new StringToReleaseVersionConverter();

    @Test
    void normalizesProjectKey() {
        assertThat(projectKeyConverter.convert(" prj-0042 "))
            .isEqualTo(new ProjectKey("PRJ-0042"));
    }

    @Test
    void rejectsMalformedProjectKey() {
        assertThatThrownBy(() -> projectKeyConverter.convert("PRJ-ABCD"))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("PRJ-1234");
    }

    @Test
    void parsesReleaseVersion() {
        assertThat(versionConverter.convert("2.4.1"))
            .isEqualTo(new ReleaseVersion(2, 4, 1));
    }

    @Test
    void rejectsIncompleteReleaseVersion() {
        assertThatThrownBy(() -> versionConverter.convert("2.4"))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("major.minor.patch");
    }
}
```

These tests verify normalization and value object syntax. There is no need to mock `ConversionService` because converters are invoked directly.

## Step 7: Test Validation and Service

Test the validator for the reserved key:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ProjectKeyValidatorTests {

    private final ProjectKeyValidator validator = new ProjectKeyValidator();

    @Test
    void rejectsReservedProjectKey() {
        assertThat(validator.isValid(new ProjectKey("PRJ-0000"), null))
            .isFalse();
    }

    @Test
    void acceptsRegularProjectKey() {
        assertThat(validator.isValid(new ProjectKey("PRJ-0042"), null))
            .isTrue();
    }
}
```

Testing the service ensures business rules are still enforced when called directly:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class ReleasePlanningServiceTests {

    private final ReleasePlanningService service = new ReleasePlanningService();

    @Test
    void rejectsMajorZeroForProduction() {
        assertThatThrownBy(() -> service.plan(
                new ProjectKey("PRJ-0042"),
                new ReleaseVersion(0, 8, 0),
                "production",
                "Initial release"))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("major 0");
    }
}
```

The service test does not start a terminal and does not depend on the parser. This is where you verify business rules that must hold for every caller.

## Step 8: Integration Testing via ShellTestClient

Unit tests do not prove that Spring Shell collected the converter beans. You need a command test running through the command registry and parser.

With Spring Shell 4.0.4, use `@ShellTest` and `ShellTestClient`:

```java
import static org.springframework.shell.test.ShellAssertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest
@ContextConfiguration(classes = ReleaseCliApplication.class)
class ReleaseCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void convertsDomainTypesAndRunsCommand() throws Exception {
        ShellScreen screen = client.sendCommand(
            "release plan --project prj-0042 --version 2.4.1 "
                + "--target staging --summary \"April release\"");

        assertThat(screen).containsText(
            "Planned PRJ-0042 version 2.4.1 for staging: April release");
    }

    @Test
    void rejectsReservedProjectKeyBeforeExecutingCommand() throws Exception {
        ShellScreen screen = client.sendCommand(
            "release plan --project PRJ-0000 --version 2.4.1 "
                + "--target staging --summary \"April release\"");

        assertThat(screen).containsText(
            "This project key is reserved and cannot be released");
    }
}
```

`ReleaseCliApplication` is the Spring Boot application class whose component scan covers `ReleaseCommands`, both converters, the validator, and the service. If the test package does not sit under the application's root package, specify the appropriate test configuration using `@ContextConfiguration` or `@Import`.

The first test proves that strings `prj-0042` and `2.4.1` are converted to domain types and the command invokes the service successfully. The second test proves that the converter accepts the syntax `PRJ-0000`, yet Bean Validation blocks the reserved value before the command method runs.

For syntactically invalid tokens like `PRJ-ABCD`, add direct converter tests to confirm conversion failure. If you want to verify parser messages at the shell level, add a separate command test; avoid coupling to the entire internal exception string because result handlers can change presentation across patch releases.

## Step 9: Verify Validator Configuration and Command Validation

If Spring Shell does not report constraint violations, check:

1. `spring-boot-starter-validation` is on the runtime classpath.
2. A Bean Validation provider is present, such as Hibernate Validator.
3. Constraints are placed directly on the command method parameters.
4. The command runs through the Spring Shell command adapter rather than a direct Java method call.
5. The command test initializes the proper Spring context and command registry.

Spring Framework provides `LocalValidatorFactoryBean` to create a Spring-managed `Validator`. For a custom `ConstraintValidator` that needs Spring bean injection, use the Spring-integrated validator factory instead of constructing a standalone `Validation.buildDefaultValidatorFactory()`. In this exercise, the validator only checks pure data, so no dependency injection is needed.

If validation needs to read a database or call an external service, consider moving that rule into the business service. Custom constraints can use Spring dependencies when created by a Spring-aware validator factory, but you should avoid turning every state check into an implicit constraint running before the command.

## Distinguishing Command Parameter Validation and Service Method Validation

Spring Shell has its own mechanism for command parameter validation: constraints are placed directly on command parameters and evaluated before the command runs.

Spring Framework method validation is a separate mechanism. For services, it requires a Bean Validation provider and `@Validated` on the class; method calls must pass through a Spring AOP proxy. For example:

```java
import jakarta.validation.constraints.NotNull;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

@Service
@Validated
public class ProjectLookupService {

    public String describe(@NotNull ProjectKey projectKey) {
        return "Project " + projectKey;
    }
}
```

Do not confuse the two mechanisms: annotations on command parameters are processed by Spring Shell at the command adapter; annotations on service methods are processed by Spring method validation when the service is invoked through a proxy. When a service forms the business boundary shared by multiple adapters, method validation or explicit domain checks protect call paths outside Spring Shell.

## Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `ConverterNotFoundException` for a custom type | Converter is not registered or Spring Shell 4.0.2 hits issue #1352. | Check component scan and upgrade to 4.0.3+; add a command integration test. |
| Converter works in unit tests but not via `@Command` | Tests only call the converter directly without testing command conversion service. | Use `ShellTestClient` to verify actual binding. |
| Malformed token causes `NullPointerException` in service | Converter returns `null` instead of throwing a conversion error. | Throw `IllegalArgumentException` with a clear message. |
| Syntactically valid string is still disallowed | Converter only checks format, not policy. | Use Bean Validation or a service/domain rule for that condition. |
| `@Pattern` cannot be applied to a value object | `@Pattern` constraint applies only to `CharSequence`. | Use a custom constraint compatible with the domain type or validate the string before conversion. |
| Validation does not execute | Missing validation provider or constraint not placed on command parameter. | Add the validation starter and check the command test context. |
| Command method still runs with invalid parameters | Validation placed inside method body after side effects occurred. | Put constraints at the command boundary and keep invariants in the service/domain. |
| Service called from another API bypasses rules | Rule exists only in the command. | Move business conditions into the service/domain layer. |
| Custom validator cannot inject a repository | Validator factory is not integrated with Spring or validator was created manually. | Use a Spring-managed Validator; for complex state checks, prefer the service. |
| Custom `ConversionService` loses default converters | Custom service does not register necessary converters. | Use the default service or register all default and custom converters. |
| `conversionService` bean causes a circular dependency | Spring Boot uses that bean name for configuration-properties binding while a converter depends on late-initialized beans. | Avoid overriding unless necessary; if a shell-specific service is needed, use a separate bean name and inspect the dependency graph. |
| Help does not describe the domain type | Option lacks `description` or format representation is unclear. | Write a concrete format description, such as `PRJ-1234` and `major.minor.patch`. |

## Pre-Completion Checklist

- [ ] Value objects have constructors/factories protecting invariants.
- [ ] `toString()` returns a concise and readable domain representation.
- [ ] Converters are stateless, thread-safe, and report errors with `IllegalArgumentException`.
- [ ] Converters are registered as Spring beans.
- [ ] Spring Shell version is verified; use 4.0.3+ when using custom converters with `@Command`.
- [ ] Command tests confirm converters are actually used.
- [ ] Conversion only validates syntax and normalizes data.
- [ ] Bean Validation checks required, blank, size, pattern, and custom policy rules.
- [ ] Validation starter/provider is present on the runtime classpath.
- [ ] Business rules are kept in the service/domain layer.
- [ ] Tests cover both valid and invalid conversions.
- [ ] Tests cover both valid and violated constraints.
- [ ] Tests cover the service independently of Spring Shell.
- [ ] Integration tests exist via `ShellTestClient`.
- [ ] No database queries or side effects are placed inside converters.

## Key Takeaways

Custom converters turn tokens into domain value objects; Bean Validation checks command parameter constraints; the service/domain layer protects business rules. Keep these three responsibilities separate so commands stay readable and business logic remains safe when invoked elsewhere. In Spring Shell 4.x, register converters as Spring beans and test via `ShellTestClient`; the bug that prevented converter beans from working with `@Command` in 4.0.2 was fixed in 4.0.3. Use `spring-boot-starter-validation` to supply a Bean Validation provider, place constraints directly on command parameters, and keep state-dependent rules in the service.

## References

- [Spring Shell 4.0.4 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html): Bean Validation on command parameters and validation timing.
- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): command options, arguments, and data types.
- [Spring Shell 4.0.4 — Testing](https://docs.spring.io/spring-shell/reference/testing.html): `@ShellTest`, `ShellTestClient`, and command testing.
- [Spring Shell issue #1352](https://github.com/spring-projects/spring-shell/issues/1352): custom converters not used with command annotations in 4.0.2 and workaround.
- [Spring Shell releases](https://github.com/spring-projects/spring-shell/releases): converter fix #1353 in 4.0.3.
- [Spring Framework 7.1 — Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html): `Converter`, `ConverterFactory`, `GenericConverter`, and `ConversionService`.
- [Spring Framework 7.1 — Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): `Validator`, `LocalValidatorFactoryBean`, custom constraints, and method validation.
- [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html): configuring the validation provider and method validation with `@Validated`.
- [Spring Boot 4.0.4 — Validation Starter](https://central.sonatype.com/artifact/org.springframework.boot/spring-boot-starter-validation/4.0.4): dependency providing Hibernate Validator for Spring Boot 4.0.4.
