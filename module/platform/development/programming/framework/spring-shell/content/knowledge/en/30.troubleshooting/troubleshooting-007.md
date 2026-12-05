# Converter or Validation Is Not Applied

When a command receives a value of the wrong type or invalid data, Spring Shell must handle it at the right stage: parsing syntax, converting tokens to Java types, checking constraints, and only then invoking the command method. If a converter or validation does not run, the root cause usually sits at the boundary between these stages: parameter type mismatch with the converter, unregistered bean, missing Bean Validation provider, constraint placed on an incompatible type, or an exception handler masking the error.

This lesson uses Spring Shell 3.1.6, Spring Boot 3.1.x, and the legacy command annotation model for illustration. The same diagnostic principles apply when registering commands via **CommandRegistration**. Always cross-check your application's actual version before applying API names or configuration from documentation for another version.

## 1. Distinguish Conversion from Validation

These two mechanisms solve different problems:

- **Conversion** transforms user-entered text tokens into the Java types required by the command.
- **Validation** checks whether already-bound values satisfy declared constraints.

Example:

~~~text
project show --code OPS-1024
~~~

The command takes a parameter of type **ProjectCode**. Spring Shell must convert the string **OPS-1024** into a **ProjectCode** object before the method runs. Afterward, if the command declares constraints such as **@NotNull** or **@Pattern**, the validator checks the corresponding value.

If the user enters:

~~~text
project show --code invalid
~~~

and the converter rejects that string, the failure happens during conversion. The command method has not been invoked yet, so validation inside the method cannot fix that parsing failure.

Conversely, if the converter constructs an object yet the object violates business rules, validation can reject it before the command runs or the service can reject it inside the use case.

## 2. Spring Shell Input Processing Flow

A command pipeline can be visualized as follows:

~~~mermaid
flowchart TD
    A["User enters command"] --> B["Parser splits command, arguments, and options"]
    B --> C["Bind tokens to parameters"]
    C --> D["ConversionService converts types"]
    D --> E["Bean Validation checks constraints"]
    E --> F["Invoke command method"]
    F --> G["Service/domain checks business rules"]
    G --> H["Result handler or exception resolver"]
    H --> I["Output and exit code"]
    D -->|Conversion error| J["Parse/conversion error"]
    E -->|Constraint error| K["ParameterValidationException"]
    G -->|Business error| L["Application exception"]
~~~

| Stage | Component | Error Example |
|---|---|---|
| Parse | Spring Shell parser | Missing required option, malformed token |
| Convert | Spring ConversionService | Unable to convert string into ProjectCode |
| Validate command | Spring Shell Bean Validation | Blank name, count out of bounds |
| Execute | Command method | Bug in command logic |
| Business validation | Service/domain | Project already exists, disallowed state |
| Handle result | Result handler/exception resolver | Error turned into an unclear message or swallowed |

When investigating, determine whether the command method is actually invoked. This is a quick indicator separating pre-invocation errors from errors inside the command or service.

## 3. Identify Symptoms Before Fixing

| Symptom | Stage to Check First |
|---|---|
| Input remains a String even though parameter declares a custom type | Converter and parameter target type |
| Reports no converter found | Bean registration and active ConversionService |
| Numbers or enums fail to convert | Token, target type, and default converters |
| Invalid values still enter the command method | Bean Validation provider and constraints |
| @NotBlank reports no error | Parameter type, annotation import, and validation provider |
| @Valid does not check fields inside an object | Cascade validation and constraints on the child object |
| Service does not reject invalid values | @Validated, method-validation proxy, or manual validation |
| Exception occurs yet terminal prints only a generic message | Exception resolver/result handler |
| Fails only in tests while real app works | Test context, component scanning, or test dependencies |
| Fails only in one profile | Conditional beans, profiles, or ConversionService configuration |

Do not start by adding a brand-new converter or validator. First identify the exact input value, the target Java type, and which layer is responsible for rejecting it.

## 4. Check the Command Parameter Signature

A converter is applied only when the source and target type pair matches. For terminal input, the source type is usually **String**. The target type is determined by the method parameter or option registration.

Example:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod("Show a project.")
    public String show(
            @ShellOption("--code") ProjectCode code) {
        return "Project code: " + code.value();
    }
}
~~~

The converter must support converting from **String** to **ProjectCode**. If the converter is declared as **Converter<String, ProjectId>**, it will not apply to a **ProjectCode** parameter.

Check the following:

- The command parameter actually has the target type you intend to convert to.
- The parameter is not declared as **Object** or **String** when expecting a domain type.
- No wrapper or generic type makes the resolved target type differ from expectations.
- The option annotation points to the exact option name the user passes.
- No overload or different command is being invoked instead.
- A positional argument is not confused with a named option.

You can verify with a temporary command that returns the bound class name and value:

~~~java
@ShellMethod("Inspect a project code.")
public String inspect(@ShellOption("--code") ProjectCode code) {
    return code.getClass().getName() + ": " + code;
}
~~~

If the command is not called, the failure occurs before invocation. If the method runs but the received type is not what you expected, recheck the method signature and registration.

## 5. Register a Custom Converter Properly

Spring Shell uses Spring's type conversion mechanism. A basic converter implements **org.springframework.core.convert.converter.Converter<S, T>**.

Domain type example:

~~~java
public record ProjectCode(String value) {

    public ProjectCode {
        if (value == null || !value.matches("[A-Z]{3}-\\d{4}")) {
            throw new IllegalArgumentException(
                    "Project code must match AAA-1234");
        }
    }
}
~~~

Converter transforming a string into the domain type:

~~~java
import java.util.Locale;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class StringToProjectCodeConverter
        implements Converter<String, ProjectCode> {

    @Override
    public ProjectCode convert(String source) {
        String normalized = source.trim().toUpperCase(Locale.ROOT);
        return new ProjectCode(normalized);
    }
}
~~~

When the converter is a bean in the ApplicationContext, Spring Shell can use it through the ConversionService configured for command execution. Ensure the converter is picked up by component scanning or declared via **@Bean**.

Command example using the converter:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod("Show a project.")
    public String show(@ShellOption("--code") ProjectCode code) {
        return "Project code: " + code.value();
    }
}
~~~

Invocation:

~~~text
shell:> project show --code ops-1024
Project code: OPS-1024
~~~

### 5.1. Keep a Converter Focused on One Job

A converter should transform and normalize data representations. Avoid placing database queries, permission checks, or complex business rules inside a converter.

For instance, a converter can check the format of a project code. Whether that code exists or whether the user is allowed to view the project belongs in the service/domain layer.

If a converter cannot convert the input, throw an appropriate unchecked exception, typically **IllegalArgumentException** with a concise message. Do not return **null** to represent invalid input, because null may be treated as a valid value or cause a failure further downstream.

### 5.2. Choose the Right Converter SPI

Spring offers several SPIs:

| SPI | When to Use |
|---|---|
| **Converter<S, T>** | One specific source/target type pair |
| **ConverterFactory<S, R>** | One source type converted to multiple target types in the same hierarchy |
| **GenericConverter** | Need to support multiple type pairs or need TypeDescriptor |
| **ConditionalGenericConverter** | Convert only when a condition on source/target types holds |

Start with **Converter<String, ProjectCode>** for a simple domain type. Use **GenericConverter** only when metadata or multiple type pairs are truly needed.

## 6. Reasons a Converter Is Not Invoked

### 6.1. Converter Is Not a Spring Bean

A class implementing **Converter** that is not registered in the ApplicationContext will not be picked up automatically just by implementing the interface.

Easily missed example:

~~~java
public class StringToProjectCodeConverter
        implements Converter<String, ProjectCode> {
    // ...
}
~~~

Without a stereotype annotation or a bean configuration declaration, the converter does not exist in the context.

Register it with **@Component**:

~~~java
@Component
public class StringToProjectCodeConverter
        implements Converter<String, ProjectCode> {
    // ...
}
~~~

Or declare it via configuration:

~~~java
@Configuration
public class CliConversionConfiguration {

    @Bean
    StringToProjectCodeConverter stringToProjectCodeConverter() {
        return new StringToProjectCodeConverter();
    }
}
~~~

Ensure the package containing the converter is covered by component scanning or the configuration class is imported into the application context.

### 6.2. Mismatched Source and Target Type Pair

Check the converter's generic signature:

~~~java
Converter<String, ProjectCode>
~~~

must match the parameter:

~~~java
ProjectCode code
~~~

Common mismatches:

- Converter target is ProjectId, while the command takes ProjectCode.
- Converter source differs from the type supplied by the parser.
- Command takes List<ProjectCode>, while the converter only converts a single string to a single ProjectCode.
- Converter is written for a DTO, while the command takes an entity.

If converting a list or array, inspect how the parser collects tokens and how ConversionService converts elements. A converter for a single element does not automatically prove every collection variant is supported.

### 6.3. Custom ConversionService Replaces Default Configuration

An application may declare its own ConversionService. If the default service is replaced without re-registering needed converters, Spring Shell may no longer see your custom converters or expected default conversions.

Common symptoms:

- Basic types that previously converted stop working after adding a ConversionService bean.
- A converter injected into another service works, yet the shell command still reports it cannot convert.
- A custom converter exists only in a manually instantiated service, not in the service used by command execution.

How to fix:

1. Identify which ConversionService instance command execution uses.
2. Verify the converter is registered on that exact instance.
3. If replacing the default service, re-add any needed default converters.
4. Avoid creating multiple distinct ConversionService instances without good reason.
5. Verify with a real shell command after updating configuration.

Spring Shell 3.1.x provides command execution APIs that accept a ConversionService. Therefore, the mere presence of a converter bean in the context does not guarantee the command uses that same service.

### 6.4. Converter Mishandles the Input Representation

Check the actual input passed from the parser to the converter:

- Are there leading or trailing spaces?
- Were quotes stripped or preserved by the parser?
- Is there a letter-case difference?
- Is there an unexpected prefix or suffix?
- Does the delimiter differ from what the converter expects?
- Are there Unicode or escape characters?

For example, the converter expects OPS-1024, but a script passes --code=OPS/1024. Those two strings differ in format, so the converter must either reject it or intentionally support the alternate format.

### 6.5. Converter Fails, but an Exception Handler Hides the Cause

A converter may run and throw an exception. If a global exception resolver catches all errors and prints only “Invalid input”, developers cannot tell whether the converter ran at all.

In development, log the exception with its cause and target type. In user-facing output, display a helpful message without leaking stack traces or sensitive data.

## 7. Check Whether ConversionService Supports the Type Pair

You can inject **ConversionService** to inspect conversion support:

~~~java
@Component
public class ConversionDiagnostics {

    private final ConversionService conversionService;

    public ConversionDiagnostics(ConversionService conversionService) {
        this.conversionService = conversionService;
    }

    public boolean supportsProjectCode() {
        return conversionService.canConvert(
                String.class,
                ProjectCode.class);
    }
}
~~~

If it returns **false**, the injected service lacks a matching converter for that type pair. If it returns **true**, that only proves this service can convert; still verify that shell commands use the same ConversionService.

You can test conversion directly in a test:

~~~java
assertThat(conversionService.canConvert(
        String.class, ProjectCode.class))
        .isTrue();

assertThat(conversionService.convert(
        "ops-1024", ProjectCode.class))
        .isEqualTo(new ProjectCode("OPS-1024"));
~~~

Do not add a diagnostic command to production code solely to test converters. Unit tests or a targeted test context are easier to control.

## 8. Check Command Parameter Validation

Spring Shell integrates Bean Validation to check constraints on command parameters and methods before executing the command.

Example:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod("Create a project.")
    public String create(
            @ShellOption("--name")
            @NotBlank
            @Size(max = 60)
            String name,

            @ShellOption("--priority")
            @Min(1)
            @Max(5)
            int priority) {

        projectService.create(name, priority);
        return "Created " + name + " with priority " + priority;
    }
}
~~~

When the user passes a blank name or a priority outside 1–5, Spring Shell can report constraint violations before invoking the method.

Example:

~~~text
shell:> project create --name "" --priority 7
The following constraints were not met:
...
~~~

If the command method still runs with invalid values, check the Bean Validation provider, annotation imports, target types, and command registration.

## 9. Install a Bean Validation Provider

Annotations like **@NotBlank**, **@Size**, and **@Min** belong to Jakarta Bean Validation. Having only the annotation API on the classpath does not guarantee an implementation provider is present to execute validation.

With Spring Boot 3.1.x, the standard dependency is:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-validation'
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

This starter brings in a Bean Validation implementation—typically Hibernate Validator—along with required dependencies.

Check:

- Is the dependency on the runtime classpath, not just test classpath?
- Is there a Bean Validation provider compatible with the Jakarta namespace?
- Was Hibernate Validator accidentally excluded via a dependency exclusion?
- Are the Spring Boot version and dependency management aligned?
- Did the context initialize a validator successfully?

Spring Shell 3.x is based on Jakarta Validation. If an application upgraded from Spring Boot 2 to Spring Boot 3 still imports **javax.validation.***, those old annotations do not belong to the namespace used by the current stack. Switch to **jakarta.validation.***.

## 10. Choose Constraints Compatible with the Data Type

A constraint applies only to data types supported by Bean Validation. Choosing an incompatible annotation can prevent validation from running as expected or cause configuration errors.

| Constraint | Compatible Types | Purpose |
|---|---|---|
| **@NotNull** | Object/reference | Disallow null |
| **@NotBlank** | String/CharSequence | Not null, not empty, and contains at least one non-whitespace character |
| **@NotEmpty** | String, collection, map, array | Not null and not empty |
| **@Size** | String, collection, map, array | Constrain size/length |
| **@Min**, **@Max** | Supported numeric types | Constrain numeric bounds |
| **@Positive**, **@PositiveOrZero** | Numeric types | Require positive or non-negative numbers |
| **@Pattern** | CharSequence | Validate against a regular expression |

Incompatible example:

~~~java
@Min(1)
String quantity
~~~

**@Min** is not meant for strings. If the command accepts a quantity, use a numeric type:

~~~java
@Min(1)
Integer quantity
~~~

If input must match a pattern before conversion, apply **@Pattern** on a String or use a converter with explicit parsing rules. Do not expect a string constraint to run after conversion has already failed.

### 10.1. Primitive vs. Wrapper Types

Primitives cannot hold null:

- **int** defaults to 0.
- **boolean** defaults to false.
- **long** defaults to 0L.

If you need to distinguish “user did not pass a value” from “user passed 0”, consider a wrapper like **Integer** or **Long** and configure the option as optional appropriately.

Example:

~~~java
public String list(
        @ShellOption(defaultValue = ShellOption.NULL)
        @NotNull
        Integer limit) {
    // ...
}
~~~

Here, the parser can supply null to the parameter if the option is omitted; **@NotNull** then has a chance to reject that value when validation runs. If a concrete default value is configured, validation checks that bound default and cannot tell whether the user explicitly supplied the option.

Required/optional semantics and validation are separate concepts. Use option configuration for syntactic requirements; use constraints to validate bound values.

## 11. Distinguish @Valid from Actual Constraints

**@Valid** is not a constraint itself. It instructs the validator to cascade into a nested object to check constraints declared on that object.

Example:

~~~java
public record OwnerDetails(
        @NotBlank String username,
        @Email String email) {
}

public record CreateProjectRequest(
        @NotBlank String name,
        @Valid OwnerDetails owner) {
}
~~~

If cascade validation is needed for **OwnerDetails**, the corresponding parameter or property must be annotated with **@Valid**, and the nested object must declare concrete constraints.

A common mistake is adding only:

~~~java
@Valid
CreateProjectRequest request
~~~

without placing constraints on fields inside the request. Without nested constraints, there are no rules for the validator to fail on.

Also verify that the object actually enters the validation path. A DTO instantiated manually inside a command method after Spring Shell finishes parameter validation will not be validated automatically merely because its fields carry annotations.

## 12. Check Annotation Imports and Placement

Several annotations share identical or similar names across different packages. Always verify the actual imports.

| Annotation | Package Needed in Boot 3 |
|---|---|
| **@NotBlank**, **@Size**, **@Min** | **jakarta.validation.constraints.*** |
| **@Valid** | **jakarta.validation.Valid** |
| **@Validated** | **org.springframework.validation.annotation.Validated** |
| Bean Validation Validator | **jakarta.validation.Validator** |
| Spring Validator | **org.springframework.validation.Validator** |

Do not confuse **org.springframework.validation.Validator** with **jakarta.validation.Validator**. They are two separate APIs:

- Jakarta Bean Validation uses constraint annotations like **@NotBlank**, **@Size**, and **@Valid**.
- Spring Validator is an interface for writing programmatic object validation via **supports** and **validate**.

Registering a Spring Validator bean does not mean Spring Shell will automatically run it to validate command parameters. If you need to invoke a Spring Validator, call it explicitly at the appropriate boundary or integrate it into the use case by design.

## 13. Distinguish Command Validation from Service Validation

Spring Shell supports validating command parameters. Spring Boot also supports method validation on Spring beans, but the two paths have different goals and triggers.

### 13.1. Command Parameter Validation

This validation runs before Spring Shell invokes the command method. Example:

~~~java
@ShellMethod("Set a project priority.")
public String setPriority(
        @Min(1) @Max(5) int priority) {
    return "Priority set to " + priority;
}
~~~

You do not need to place **@Validated** on the command class just to use Spring Shell's built-in Bean Validation integration.

### 13.2. Service Method Validation

If a service is called from multiple adapters, constraints can be placed at the service layer:

~~~java
import jakarta.validation.constraints.Min;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

@Service
@Validated
public class ProjectService {

    public Project findById(@Min(1) Long id) {
        // ...
    }
}
~~~

In Spring Boot 3.1.x, method validation is auto-configured when a Bean Validation implementation is on the classpath. The class containing constrained methods must be marked **@Validated** so Spring creates a method-validation proxy.

Common reasons service method validation does not run:

- Missing provider such as Hibernate Validator.
- Class lacks **@Validated**.
- Self-invocation from within the same object, bypassing the Spring proxy.
- Service created with **new** instead of injected as a Spring bean.
- Bean missing from ApplicationContext or altered by proxy/configuration.
- Constraint placed on a different method than the one actually invoked.

Service validation protects use cases regardless of caller. Command validation gives users early input feedback tied to CLI syntax. If both enforce the same rule, keep messages consistent and avoid conflicting validation paths.

## 14. Check Validation Groups and Custom Constraints

Bean Validation validates the **Default** group unless another group is specified. If a constraint is assigned to a custom group while validation runs only the default group, that constraint will not fire.

Example:

~~~java
public interface CreateChecks {
}

public record CreateProjectRequest(
        @NotBlank(groups = CreateChecks.class)
        String name) {
}
~~~

If the application uses custom groups, verify that the validator call passes that group. Do not assume declaring a group on an annotation causes Spring Shell to select it automatically.

For custom constraints, check:

- Does the annotation carry **@Constraint(validatedBy = ...)**?
- Does it have **@Retention(RUNTIME)**?
- Does **@Target** include the required element types?
- Does it declare **message**, **groups**, and **payload** per Bean Validation?
- Does the validator properly implement **ConstraintValidator<A, T>**?
- Does **isValid** handle null according to the constraint contract?
- Are there tests for valid, invalid, and null inputs?

If a custom constraint is never invoked, check the annotation metadata before changing Spring Shell setup.

## 15. Exception Handling Can Mask Validation Errors

Spring Shell 3.1.x uses **ParameterValidationException** when one or more command parameters violate Bean Validation constraints.

If the application has a global exception resolver catching every **RuntimeException**, validation errors may be turned into a generic message. This misleads users into thinking constraints did not run.

Check:

- Do logs record **ParameterValidationException**?
- Which resolver executes first?
- Is there a command- or component-specific resolver?
- Does a global resolver catch exceptions too broadly?
- Does the resolver return a useful message and preserve the proper exit code?
- Does error handling accidentally return a success result?

In development, log the exception type and cause. In production, show a clear message without exposing sensitive data or stack traces.

Do not catch all exceptions inside a command and return an empty string. Doing so lets the command fail silently without telling the user why.

## 16. Diagnostic Workflow When a Converter Is Not Applied

Follow these steps in order:

1. Record the exact command and tokens entered by the user.
2. Identify the Java type of the command parameter.
3. Determine which source/target pair the converter must support.
4. Verify the converter is registered as a Spring bean.
5. Check component scanning and active profiles.
6. Check the ConversionService used by command execution.
7. Check **canConvert(String.class, TargetType.class)** if you can inject that service.
8. Invoke conversion directly in a unit test.
9. Run the command via **ShellTestClient** to verify the actual parsing path.
10. If the converter runs and fails, inspect exceptions and input normalization.

Do not modify the parser, option registration, and converter all at once. Change one piece and re-run with the same input to pinpoint the true cause.

## 17. Diagnostic Workflow When Validation Is Not Applied

1. Determine whether the command method is invoked.
2. Verify the constraint is placed on the right parameter or method.
3. Verify imports use **jakarta.validation.***.
4. Verify the constraint matches the parameter's data type.
5. Verify a Bean Validation provider exists on the runtime classpath.
6. Verify command registration flows through Spring Shell command execution.
7. Verify the constraint belongs to the active validation group.
8. Verify **@Valid** is applied to nested objects and child objects define constraints.
9. If the failure is in a service, check **@Validated** and proxying.
10. Check whether an exception resolver hides **ParameterValidationException** or **ConstraintViolationException**.

Use an input guaranteed to violate the constraint, such as an empty string for **@NotBlank** or 0 for **@Min(1)**. Avoid inputs that a converter might normalize into a valid value.

## 18. Testing a Converter Independently

Converters should have unit tests that do not boot the shell.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class StringToProjectCodeConverterTests {

    private final StringToProjectCodeConverter converter =
            new StringToProjectCodeConverter();

    @Test
    void convertsLowercaseCodeToCanonicalForm() {
        ProjectCode result = converter.convert("ops-1024");

        assertThat(result.value()).isEqualTo("OPS-1024");
    }

    @Test
    void rejectsInvalidCode() {
        assertThatThrownBy(() -> converter.convert("invalid"))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

This unit test verifies converter logic. It does not yet prove Spring registered the converter into ApplicationContext or that Spring Shell uses it.

## 19. Testing a Converter Through Shell Commands

Use **@ShellTest** to verify registration, parsing, and conversion together.

~~~java
import static org.awaitility.Awaitility.await;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectCommandConversionTests {

    @Autowired
    ShellTestClient client;

    @Test
    void commandReceivesConvertedProjectCode() {
        var session = client.nonInterative(
                "project", "show",
                "--code", "ops-1024")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("OPS-1024"));
    }
}
~~~

In Spring Shell 3.1.x, the non-interactive client method is named **nonInterative**. Newer releases may fix the spelling; use the API matching your project's version.

Add a test for invalid input:

~~~java
var session = client.nonInterative(
        "project", "show",
        "--code", "invalid")
        .run();
~~~

Assert that the screen shows the conversion error message or the message produced by your application's resolver. Do not merely check that the test throws no exception, because Spring Shell may catch exceptions and render them to the terminal.

## 20. Testing Command Parameter Validation

A shell test should confirm the command does not execute when constraints are violated. You can mock a service to verify zero interactions.

~~~java
import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectCommandValidationTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;

    @Test
    void blankNameIsRejectedBeforeCommandRuns() {
        var session = client.nonInterative(
                "project", "create",
                "--name", "",
                "--priority", "3")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("must not be blank"));

        verifyNoInteractions(projectService);
    }
}
~~~

This example assumes the command invokes **ProjectService** after validation passes and that the provider's default message contains **must not be blank**. In real applications, assert a stable application-defined message or a fragment appropriate for the active locale.

If you want to verify the command method itself did not run, use a spy or mock a dependency called by the command. Do not infer non-execution solely from terminal text.

## 21. Testing Service Method Validation

If a service is protected with **@Validated**, test it through the Spring bean rather than instantiating it with **new**.

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import jakarta.validation.ConstraintViolationException;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProjectServiceValidationTests {

    @Autowired
    ProjectService projectService;

    @Test
    void rejectsNonPositiveId() {
        assertThatThrownBy(() -> projectService.findById(0L))
                .isInstanceOf(ConstraintViolationException.class);
    }
}
~~~

This test requires a configured Bean Validation provider and Spring method-validation proxy. If an internal method call originates from the same object, it may bypass the proxy; inspect the application's actual call path.

If Spring Boot already auto-configures method validation from the validation starter dependency, do not create an extra **MethodValidationPostProcessor** unless the application has a specific configuration reason. Avoid registering multiple conflicting processors or validators.

## 22. Common Errors and Resolutions Table

| Symptom | Common Cause | Resolution |
|---|---|---|
| No converter found | Converter is not a bean | Register with @Component or @Bean |
| Converter bean exists yet command ignores it | Shell uses a different ConversionService | Inspect the ConversionService used by command execution |
| Only one command fails to convert | Parameter target type differs from converter | Match source/target generic parameters |
| Converter receives unexpected string | Quoting, whitespace, or tokenization | Log actual input and test tokenization |
| Numbers or enums fail conversion | Input violates format or enum constants | Check token and parameter type |
| Adding ConversionService broke default converters | Replaced default service without re-adding defaults | Preserve built-in converters alongside custom converters |
| @NotBlank does not run | Missing provider or wrong annotation namespace | Add validation starter, use Jakarta |
| @Min does not apply to String | Constraint incompatible with type | Switch to numeric type or use @Pattern |
| @NotNull does not catch 0 | Primitive parameters cannot be null | Use wrapper type or numeric constraint |
| @Valid reports no error | Missing nested constraints or cascade annotation | Add nested constraints and verify @Valid |
| Service method validation does not run | Missing @Validated or proxy bypassed | Invoke through the Spring bean proxy |
| Validation runs but shows generic message | Exception resolver catches too broadly | Handle validation exceptions explicitly |
| Fails only in tests | Test lacks provider or context does not register command | Check test dependencies and @ShellTest |
| Fails only in one profile | Converter/validator excluded by profile condition | Inspect beans per active profile |
| Custom constraint does not run | Wrong annotation metadata or validator | Check @Constraint, @Target, @Retention |

## 23. Quick Diagnostic Checklist

- [ ] Determined whether the command method is invoked.
- [ ] Recorded the exact command and input tokens.
- [ ] Identified the parameter's target Java type.
- [ ] Converter matches the exact source and target types.
- [ ] Converter is registered in the Spring ApplicationContext.
- [ ] Converter package is covered by component scanning.
- [ ] Command execution uses the expected ConversionService.
- [ ] Custom ConversionService retains required built-in converters.
- [ ] Converter rejects invalid input with a clear exception.
- [ ] Bean Validation provider is on the runtime classpath.
- [ ] Constraints use the jakarta.validation namespace.
- [ ] Constraints match parameter data types.
- [ ] Distinguished @Valid from value constraints such as @NotBlank.
- [ ] Distinguished command parameter validation from service method validation.
- [ ] Service class carries @Validated when AOP method validation is needed.
- [ ] Service calls go through the Spring proxy.
- [ ] Exception resolver does not mask the root cause.
- [ ] Unit tests cover converters and validation rules.
- [ ] Shell tests verify real parsing, conversion, and validation paths.

## 24. Hands-on Exercise: Fixing Converter and Validation Bugs in Project CLI

Suppose the current command is:

~~~java
@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod("Create a project.")
    public String create(
            @ShellOption("--code") ProjectCode code,
            @ShellOption("--name") String name,
            @ShellOption("--priority") int priority) {
        projectService.create(code, name, priority);
        return "Created " + code + " / " + name;
    }
}
~~~

Users report:

- **--code ops-1024** is not converted into ProjectCode.
- **--name ""** is still accepted.
- **--priority 0** still enters the command method.

Perform the following steps:

1. Write unit tests for StringToProjectCodeConverter with valid and invalid inputs.
2. Register the converter as a bean in the ApplicationContext.
3. Verify the target type of the code parameter.
4. Run shell tests to confirm the converter is actually invoked.
5. Add spring-boot-starter-validation if the application lacks a provider.
6. Add @NotBlank to name and @Min(1), @Max(5) to priority.
7. Verify annotation imports use Jakarta.
8. Write shell tests with an empty name and priority equal to 0.
9. Verify the service or dependencies are not invoked when validation fails.
10. Verify the exception resolver displays a clear error message.
11. Run the same command in non-interactive mode tests.
12. Document the root cause, changes, and regression tests.

Expected output:

~~~text
shell:> project create --code ops-1024 --name inventory-api --priority 3
Created OPS-1024 / inventory-api

shell:> project create --code invalid --name inventory-api --priority 3
Conversion error: expected project code such as OPS-1024

shell:> project create --code ops-1024 --name "" --priority 3
Validation error: name must not be blank

shell:> project create --code ops-1024 --name inventory-api --priority 0
Validation error: priority must be between 1 and 5
~~~

The messages above illustrate the expected outcomes. An application may use different wording, but it must clearly separate conversion failures, constraint violations, and business errors.

## 25. Conclusion

When a converter or validation is not applied, locate the exact stage in the Spring Shell pipeline. Conversion turns tokens into Java types; Bean Validation verifies constraints on bound values; the service/domain layer enforces business rules.

Register converters for the right type pairs in the active ApplicationContext and ConversionService. For Bean Validation, ensure a provider is on the runtime classpath, use the Jakarta namespace, and pick constraints compatible with parameter types. Use **@Valid** to cascade into nested objects, and **@Validated** for Spring bean method validation when proxying is required.

Finally, verify with both unit tests and shell tests. Unit tests validate individual converters and rules; shell tests prove that command registration, parsing, conversion, validation, and exception handling work together in the real application.

## References

- [Spring Shell 3.1.6 Reference: Options and Validation](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: CommandExecution](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandExecution.html)
- [Spring Shell 3.1 API: ParameterValidationException](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/ParameterValidationException.html)
- [Spring Shell 3.1 API: ShellTestClient](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Framework: Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
- [Spring Framework: Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Framework: Spring Validator Interface](https://docs.spring.io/spring-framework/reference/core/validation/validator.html)
- [Spring Boot 3.1 Reference: Validation](https://docs.spring.io/spring-boot/docs/3.1.x/reference/htmlsingle/)
