# Spring ConversionService and Version-Specific Integration Scope

When a user enters a command, Spring Shell receives the tokens as plain text. To invoke a method with parameters of type `ProjectId`, `LocalDate`, `Duration`, or a custom domain type, the shell needs to convert the input strings into the corresponding Java types. Spring Framework provides this conversion mechanism through `ConversionService` and SPIs such as `Converter`, `ConverterFactory`, and `GenericConverter`.

Spring Shell integrates Spring's conversion mechanism into command parameter resolution. However, the integration scope varies across API generations and how commands are registered. Spring Shell 3.x has `ShellConversionServiceSupplier` and argument resolvers; Spring Shell 4.x uses the new command model and executes methods via an adapter with `ConfigurableConversionService`. Therefore, when adding a custom converter, you need to identify the exact pipeline your application version uses.

This lesson explains the role of `ConversionService`, how to create converters for custom types, how Spring Shell uses converters during parameter binding, and the differences across Spring Shell 3.x, 4.0.0–4.0.2, and 4.0.3+.

## 1. Why Do Commands Need Type Conversion?

A command line consists primarily of text. For example:

~~~text
project show --id 1042
report export --since 2026-01-01 --format csv
task schedule --delay 15m
~~~

Meanwhile, Java methods can declare strongly typed parameters:

~~~java
public String show(ProjectId id) { ... }

public String export(LocalDate since, ReportFormat format) { ... }

public String schedule(Duration delay) { ... }
~~~

Without a conversion mechanism, every command would have to read strings manually, call `parseLong`, `LocalDate.parse`, inspect enums by hand, or write duration-parsing logic. That duplicates code and leads to inconsistent error handling.

`ConversionService` provides a single entry point to convert a value from a source type to a target type. In Spring Shell, this service is used while resolving option and argument values before invoking the command method.

The processing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["User enters command"] --> B["Parser splits command, options, arguments"]
    B --> C["Resolver retrieves text value"]
    C --> D["ConversionService finds matching converter"]
    D --> E{"Conversion succeeded?"}
    E -- "No" --> F["Report conversion error"]
    E -- "Yes" --> G["Value has Java type"]
    G --> H["Validation"]
    H --> I{"Valid?"}
    I -- "No" --> J["Report validation error"]
    I -- "Yes" --> K["Invoke command method"]
~~~

The parser determines which tokens belong to the command and each parameter. `ConversionService` turns text values into Java types. Validation verifies whether the converted values satisfy constraints. Only then does Spring Shell invoke the command method.

## 2. Spring Framework's ConversionService

`ConversionService` resides in the `org.springframework.core.convert` package. It is the API used to check and execute conversions between data types.

Commonly used methods:

~~~java
public interface ConversionService {

    boolean canConvert(Class<?> sourceType, Class<?> targetType);

    <T> T convert(Object source, Class<T> targetType);

    boolean canConvert(
            TypeDescriptor sourceType,
            TypeDescriptor targetType);

    Object convert(
            Object source,
            TypeDescriptor sourceType,
            TypeDescriptor targetType);
}
~~~

The first two methods work with `Class`. The latter two use `TypeDescriptor` to carry extra information about generic types, fields, method parameters, or annotations associated with the data.

Usage example:

~~~java
ConversionService conversionService = ...;

boolean supported = conversionService.canConvert(
        String.class,
        Integer.class);

Integer quantity = conversionService.convert("25", Integer.class);
~~~

If the service has a matching converter, the result is the integer `25`. If no converter matches or the input cannot be converted, the operation can throw an exception.

### 2.1. ConversionService and ConverterRegistry

`ConversionService` focuses on checking and performing conversions. Registering converters belongs to `ConverterRegistry`.

Many Spring implementations such as `GenericConversionService` implement both roles simultaneously. Thus, a single object can be used both to convert data and to register additional converters.

Common implementations:

| Implementation | Role |
|---|---|
| DefaultConversionService | Provides a default set of converters for common types |
| GenericConversionService | General-purpose conversion engine allowing converter registration |
| FormattingConversionService | Extends the conversion mechanism with formatters and parsers |
| ApplicationConversionService | Collection of converters and formatters commonly used in Spring Boot applications |

Do not create a new `ConversionService` for every command invocation. Spring designs this service to be stateless so it can be initialized at application startup and shared across threads.

### 2.2. Conversion with Generic Type Support

`TypeDescriptor` is useful when the target type is not just a simple class. For example, an application may need to convert a list of strings into a list of integers.

~~~java
List<String> rawValues = List.of("10", "20", "30");

TypeDescriptor sourceType = TypeDescriptor.collection(
        List.class,
        TypeDescriptor.valueOf(String.class));

TypeDescriptor targetType = TypeDescriptor.collection(
        List.class,
        TypeDescriptor.valueOf(Integer.class));

Object converted = conversionService.convert(
        rawValues,
        sourceType,
        targetType);
~~~

If the service has an element converter and a collection converter, the result can be a `List<Integer>`. `TypeDescriptor` lets Spring know the element types rather than only seeing that both sides are `List`.

## 3. SPIs for Building Converters

Spring Framework provides several levels of extension. Start with the simplest SPI that meets your requirements.

### 3.1. Converter<S, T>

`Converter<S, T>` is used when converting one specific source type to one specific target type.

~~~java
public interface Converter<S, T> {
    T convert(S source);
}
~~~

Example converting a string into `ProjectId`:

~~~java
public record ProjectId(long value) {

    public ProjectId {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Project ID must be greater than zero");
        }
    }
}
~~~

~~~java
@Component
public class StringToProjectIdConverter
        implements Converter<String, ProjectId> {

    @Override
    public ProjectId convert(String source) {
        try {
            return new ProjectId(Long.parseLong(source.trim()));
        }
        catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "Project ID must be a positive integer", ex);
        }
    }
}
~~~

This converter accepts a string such as `1042` and produces `ProjectId(1042)`. Blank strings, letters, or invalid numbers cause conversion to fail with a clear message.

Per Spring's contract, the `source` passed to `Converter.convert` is non-null. A converter may throw an unchecked exception when the source value is invalid; `IllegalArgumentException` is the appropriate way to signal unconvertible data. Implementations should be safe for concurrent calls and hold no mutable state across conversions.

### 3.2. ConverterFactory<S, R>

`ConverterFactory` is suitable when one source type can convert to multiple target types belonging to the same hierarchy.

For example, converting strings into multiple enum types. Instead of writing separate converters for `String -> ReportFormat`, `String -> UserRole`, and `String -> TaskStatus`, you can create a single factory for the enum hierarchy:

~~~java
public interface ConverterFactory<S, R> {
    <T extends R> Converter<S, T> getConverter(Class<T> targetType);
}
~~~

The factory receives the target class to produce the matching converter. Spring can use the same factory for many different enum types.

Use `ConverterFactory` when conversion logic is shared across a family of target types. If there is only one specific type pair, `Converter<S, T>` is simpler and easier to read.

### 3.3. GenericConverter

`GenericConverter` is more flexible. It can support multiple source/target type pairs and receives `TypeDescriptor` on both sides.

~~~java
public interface GenericConverter {

    Set<ConvertiblePair> getConvertibleTypes();

    Object convert(
            Object source,
            TypeDescriptor sourceType,
            TypeDescriptor targetType);
}
~~~

For example, a generic converter can handle multiple identifier formats or read metadata from annotations on the target parameter.

~~~java
@Component
public class StringToProjectIdGenericConverter
        implements GenericConverter {

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return Set.of(
                new ConvertiblePair(String.class, ProjectId.class));
    }

    @Override
    public Object convert(
            Object source,
            TypeDescriptor sourceType,
            TypeDescriptor targetType) {

        return new ProjectId(
                Long.parseLong(((String) source).trim()));
    }
}
~~~

In this example there is only one type pair, so `Converter<String, ProjectId>` would be more concise. Only choose `GenericConverter` when you need its generality.

### 3.4. ConditionalGenericConverter

If a converter only applies under certain conditions, you can implement `ConditionalGenericConverter`. This interface adds the `matches(sourceType, targetType)` method to decide whether the converter applies to a specific type pair.

For example, a converter might only apply when the target parameter is marked with a specific annotation. This is useful when the same Java type has multiple representations depending on context.

Avoid complex conditions when a dedicated `Converter` is already clear enough. The simpler the converter selection rules, the easier it is to test and maintain.

## 4. Default Converters and Common Data Types

Spring includes built-in converters for common types. Depending on implementation and version, common type groups include:

| Source Type | Target Type | Example |
|---|---|---|
| String | Integer, Long, Double | `"42"` to `42` |
| String | Boolean | `"true"` to `true` |
| String | Enum | `"CSV"` to `ReportFormat.CSV` |
| String | Character | `"A"` to character `'A'` |
| String | Locale | `"vi-VN"` to the corresponding locale |
| Collection | Collection | Converts each element when a matching converter exists |
| Array | Array | Converts elements of an array |

Do not assume every date-time string will be parsed according to an arbitrary format. Date-time types may require a formatter or converter tailored to the input format. If the CLI expects ISO dates, document that syntax in help text and test with real data.

Example command accepting an enum:

~~~java
public enum ReportFormat {
    CSV,
    JSON,
    XML
}
~~~

~~~java
@ShellMethod("Export a report.")
public String export(ReportFormat format) {
    return "Export format: " + format;
}
~~~

Users can enter enum values according to the conversion rules supported by the service. Verify exact case-handling on your project's version; if the CLI needs to accept multiple casings, write a custom converter to normalize input.

## 5. Where Does Spring Shell Use ConversionService?

Spring Shell does not convert an entire command line directly into objects. The parser first identifies the command name, options, and arguments. Next, the parameter resolution layer retrieves the text values and asks `ConversionService` to convert them into the method parameter types.

Example:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod("Show a project by ID.")
    public String show(
            @ShellOption(value = "--id") ProjectId id) {
        return "Project ID: " + id.value();
    }
}
~~~

When the user enters:

~~~text
shell:> project show --id 1042
~~~

Spring Shell reads the text value `1042`, identifies the target parameter as `ProjectId`, and looks up a `String -> ProjectId` converter. If conversion succeeds, the method receives a `ProjectId` object. The command does not need to call `Long.parseLong` itself.

If no suitable converter exists, or the converter rejects the value, Spring Shell cannot construct the parameter of the requested type and the command method is not invoked.

### 5.1. Distinguishing Parsing, Conversion, and Validation

| Phase | Responsibility | Example |
|---|---|---|
| Parsing | Split command name, options, and arguments | Recognize `--id 1042` |
| Conversion | Convert string to Java type | `"1042"` to `ProjectId` |
| Validation | Check data constraints | ID must be greater than `0` |
| Business logic | Execute domain behavior | Look up project in repository |

Converters should handle transforming data representations to the target type. Do not turn a converter into the place where all business logic runs.

For example, `StringToProjectIdConverter` should only parse the number and construct the value object. Whether the project exists or whether the user has access to the project belongs in the service or business validation.

## 6. Integration Scope in Spring Shell 3.x

Spring Shell 3.x includes legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. In this pipeline, argument resolvers use `ConversionService` to convert resolved string values to method parameter types.

The 3.1.x API illustrates this relationship clearly:

- `AbstractArgumentMethodArgumentResolver` receives a `ConversionService` in its constructor and uses it to convert `String` values to target parameter types.
- `OptionMethodArgumentResolver` also receives `ConversionService`.
- `ParameterResolverAutoConfiguration` creates the argument resolvers based on `ShellConversionServiceSupplier`.
- `ShellConversionServiceSupplier` is the interface supplying the `ConversionService` dedicated to Spring Shell.

Therefore, in Spring Shell 3.x, distinguish the `ConversionService` used for shell argument binding from other conversion usages in the same Spring `ApplicationContext`.

### 6.1. Registering a Converter as a Spring Bean

The Spring Shell 3.0 documentation describes customizing conversion by placing `Converter`, `ConverterFactory`, or `GenericConverter` beans into the `ApplicationContext`. The shell-specific conversion service uses matching converters to process command parameters.

Example:

~~~java
@Component
public class StringToProjectIdConverter
        implements Converter<String, ProjectId> {

    @Override
    public ProjectId convert(String source) {
        return new ProjectId(Long.parseLong(source.trim()));
    }
}
~~~

A legacy command can declare `ProjectId` directly:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod("Show a project.")
    public String show(
            @ShellOption(value = "--id") ProjectId projectId) {
        return "Project ID: " + projectId.value();
    }
}
~~~

With default Spring Shell 3.x configuration, a converter is registered as a bean so Shell can use it. Verify with a real shell test rather than only checking that Spring created the converter bean.

### 6.2. ShellConversionServiceSupplier

`ShellConversionServiceSupplier` resides in the `org.springframework.shell.config` package and supplies a `ConversionService` dedicated to the shell.

In Spring Shell 3.1.x, auto-configuration uses this supplier to build the argument resolvers. If you need to change how the shell provides its conversion service, consider supplying a custom implementation of this interface.

When replacing the default supplier, ensure the new conversion service retains the basic converters your commands rely on. Creating an empty service and adding only custom converters can break standard conversions such as numbers, booleans, or enums.

Do not override the supplier just to add a single converter if the default configuration already discovers converter beans automatically. Verify the existing behavior first, and only replace the supplier when you genuinely need control over the converter set or service initialization.

### 6.3. CommandParser in the Programmatic Registration Model

Spring Shell 3.1.x also provides `CommandParser.of(conversionService, registrations, config)`. This shows that the programmatic parser also takes a `ConversionService` to process values according to `CommandRegistration` metadata.

General example:

~~~java
CommandParser parser = CommandParser.of(
        conversionService,
        commandRegistrations,
        parserConfig);
~~~

If the application constructs its own parser or command runtime, pass the exact conversion service the application intends to use. A custom parser configured with a different service can behave differently from the default shell runtime.

## 7. Integration Scope in Spring Shell 4.x

Spring Shell 4.x removes legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. Commands are declared with `@Command`, and parameters use `@Option` or `@Argument`.

As of Spring Shell 4.0.3, `MethodInvokerCommandAdapter` receives a `ConfigurableConversionService` along with a `Validator` to convert and validate method parameters. Conversion therefore still belongs to Spring Framework's mechanism, now wired into the new command execution pipeline.

Example:

~~~java
package com.example.customercli.command;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    @Command(name = "project show", description = "Show a project")
    public String show(
            @Option(longName = "id", required = true) ProjectId projectId) {
        return "Project ID: " + projectId.value();
    }
}
~~~

The converter remains a Spring bean:

~~~java
@Component
public class StringToProjectIdConverter
        implements Converter<String, ProjectId> {

    @Override
    public ProjectId convert(String source) {
        return new ProjectId(Long.parseLong(source.trim()));
    }
}
~~~

In Spring Shell 4.0.3, the release notes document a bug where custom converters failed to work with commands declared using `@Command` and confirm that this bug was fixed. Therefore, if an application uses custom converters with annotation commands, check your exact version and prefer testing on 4.0.3 or later.

Do not copy imports or configuration verbatim from 3.x and apply them as-is to 4.x. Annotation packages, command adapters, and shell initialization mechanisms have changed. Spring Framework's `ConversionService` remains the foundation, while the integration point with Spring Shell depends on the API generation.

## 8. Distinguishing Spring ConversionService from Spring Boot Property Conversion

Spring Boot also uses conversion when binding external configuration values to `@ConfigurationProperties`. However, that is a separate pipeline from Spring Shell command parameter conversion.

For example, a converter can be annotated with `@ConfigurationPropertiesBinding` to serve configuration binding:

~~~java
@Component
@ConfigurationPropertiesBinding
public class StringToRegionConverter
        implements Converter<String, Region> {

    @Override
    public Region convert(String source) {
        return Region.valueOf(source.trim().toUpperCase(Locale.ROOT));
    }
}
~~~

The `@ConfigurationPropertiesBinding` annotation indicates scope for configuration properties binding. Do not treat this annotation as a substitute for verifying the shell conversion pipeline.

Spring Boot may request the bean named `conversionService` very early during startup to bind configuration. Consequently, the conversion service used for property binding should avoid depending on uninitialized beans or heavy services.

| Usage Site | Purpose | What to Check |
|---|---|---|
| Spring Framework ConversionService | Type conversion inside the container and direct API calls | Bean/service being injected |
| Spring Boot property binding | Converting configuration values to `@ConfigurationProperties` types | `conversionService` bean, converter binding, and initialization timing |
| Spring Shell 3.x | Converting options/arguments to command parameters | `ShellConversionServiceSupplier` and argument resolvers |
| Spring Shell 4.x | Converting command method parameters | `ConfigurableConversionService` in method adapter and Spring Shell version |

A converter can be used in multiple places if registered in the corresponding registries. However, the mere existence of a converter bean in the `ApplicationContext` is not enough to conclude that every conversion pipeline uses it in the same way.

## 9. Choosing the Right SPI for Your Requirements

| Requirement | SPI to Choose | Example |
|---|---|---|
| One source and target type pair | `Converter<S, T>` | `String -> ProjectId` |
| Multiple target types in one hierarchy | `ConverterFactory<S, R>` | `String -> enums` |
| Multiple type pairs and `TypeDescriptor` needed | `GenericConverter` | Conversion based on generic metadata |
| Converter only applies conditionally | `ConditionalGenericConverter` | Only convert when parameter has an annotation |
| Locale-aware input/output formatting | `Formatter<T>` in an appropriate formatting registry | Locale-specific dates or numbers |

Prefer `Converter` for standard cases. `GenericConverter` and `ConditionalGenericConverter` offer greater capability, yet also make registration and selection logic more complex.

If locale-specific data formatting is needed, consider `Formatter` and `FormattingConversionService`. Do not confuse formatters with basic converters: formatters typically support both parsing and printing, whereas converters focus on one-way conversion between two types.

## 10. Designing Safe and Maintainable Converters

A converter is invoked while Spring Shell prepares parameters for a command. Therefore, converters should be lightweight, deterministic, and side-effect free.

### 10.1. Convert Data Representation Only

A converter should turn a string into a data type:

~~~text
"1042" -> ProjectId(1042)
~~~

Do not execute repository queries inside a converter:

~~~java
// Don't: converter accesses the database to load an entity
Project project = projectRepository.findById(Long.parseLong(source))
        .orElseThrow(...);
~~~

If a converter hits the database, parsing a parameter becomes an I/O operation, depends on transactions, and introduces unpredictable failures. Instead, convert to `ProjectId` and let the service look up the project:

~~~java
@Service
public class ProjectService {

    private final ProjectRepository repository;

    public ProjectService(ProjectRepository repository) {
        this.repository = repository;
    }

    public Project find(ProjectId id) {
        return repository.findById(id.value())
                .orElseThrow(() ->
                        new IllegalArgumentException("Project not found"));
    }
}
~~~

### 10.2. Normalize Input Intentionally

If you want to accept leading/trailing whitespace or case-insensitive input, normalize explicitly inside the converter:

~~~java
String normalized = source.trim().toUpperCase(Locale.ROOT);
~~~

Do not strip characters automatically or transform strings in ways that alter meaning. For case-sensitive identifiers, preserving casing can be a business requirement.

### 10.3. Error Messages Must Help Users Fix the Command

Instead of letting a technical error like `NumberFormatException` surface directly, a converter can throw `IllegalArgumentException` with a concise message:

~~~java
throw new IllegalArgumentException(
        "Project ID must be a positive integer");
~~~

Users can immediately see that a positive integer is required. Avoid exposing internal details or long stack traces for routine input errors.

### 10.4. Keep Converters Stateless and Thread-Safe

Spring may share the conversion service across multiple commands and threads. Therefore:

- Do not store previous conversion inputs in mutable fields.
- Do not mutate the registry while commands are executing.
- Do not use unsynchronized static variables as caches.
- If caching is needed, choose a bounded, thread-safe mechanism.
- Do not hold open resources such as streams or connections after conversion.

## 11. Conversion Does Not Replace Validation

A string may convert validly into a Java type yet still be invalid for the domain.

Examples:

- `"0"` converts to `ProjectId(0)` if the constructor allows it, even though IDs must be greater than `0`.
- `"2026-02-31"` is not a valid calendar date, so parsing fails.
- `"999999"` is a valid integer, yet no matching project exists.
- `"admin"` may convert to enum `Role.ADMIN`, yet the current user lacks permission to grant that role.

Split responsibilities cleanly:

1. The converter determines whether the string can represent the target type.
2. Constructors or value objects guard basic type invariants.
3. Bean Validation checks parameter or object constraints.
4. Services check existence, authorization, and business rules.

Do not use converters to check permissions or decide business state.

## 12. Testing Converters and Spring Shell Integration

A converter should be tested in isolation before wiring it into commands.

### 12.1. Converter Unit Tests

~~~java
class StringToProjectIdConverterTests {

    private final StringToProjectIdConverter converter =
            new StringToProjectIdConverter();

    @Test
    void convertsPositiveInteger() {
        ProjectId result = converter.convert("1042");

        assertThat(result.value()).isEqualTo(1042);
    }

    @Test
    void rejectsNonNumericValue() {
        assertThatThrownBy(() -> converter.convert("abc"))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsZero() {
        assertThatThrownBy(() -> converter.convert("0"))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

Unit tests verify conversion logic, yet do not prove Spring Shell uses the converter.

### 12.2. Testing ConversionService

When testing a specific service, you can verify convertibility:

~~~java
assertThat(conversionService.canConvert(
        String.class,
        ProjectId.class)).isTrue();

ProjectId projectId = conversionService.convert(
        "1042",
        ProjectId.class);

assertThat(projectId.value()).isEqualTo(1042);
~~~

Obtain the exact service the application intends to test. If you inject a general Spring `ConversionService` while the shell uses a separate shell-specific service, this test does not prove the command runtime can convert it.

### 12.3. Integration Testing Through the Shell

In Spring Shell 4.x, use `@ShellTest` and `ShellTestClient` to send commands through the real pipeline:

~~~java
@ShellTest
@ContextConfiguration(classes = CustomerCliApplication.class)
class ProjectCommandConversionTests {

    @Autowired
    private ShellTestClient client;

    @Test
    void convertsProjectIdForCommandParameter() throws Exception {
        ShellScreen screen = client.sendCommand(
                "project show --id 1042");

        ShellAssertions.assertThat(screen)
                .containsText("Project ID: 1042");
    }
}
~~~

Integration tests should verify:

- The converter bean is discovered.
- The shell conversion pipeline picks up the converter.
- Command parameters bind to the expected type.
- The command method receives the expected value.
- Invalid values produce an appropriate error message.
- Behavior matches across interactive and non-interactive modes if the application supports both.

In Spring Shell 3.x, use that version's test harness and ensure tests actually pass through the argument resolvers. Do not just call `converter.convert()` directly and conclude shell integration works.

## 13. Version-Specific Testing Matrix

| Version | Command Model | Conversion Integration Point | What to Verify |
|---|---|---|---|
| Spring Shell 3.0.x | `@ShellComponent`, `@ShellMethod` | Spring `ConversionService` in method argument resolvers | Whether converter beans are added to the shell conversion service |
| Spring Shell 3.1.x–3.4.x | Legacy annotations and `@Command`/registration models per version | `ShellConversionServiceSupplier`, resolvers, and parser | Right supplier, right parser, converter works for parameter types |
| Spring Shell 4.0.0–4.0.2 | New `@Command`, `@Option`, `@Argument` annotations | `ConfigurableConversionService` of method command adapter | May hit integration bug with custom converters and `@Command` |
| Spring Shell 4.0.3+ | New annotations | Method adapter using `ConfigurableConversionService` | Custom converter bug with `@Command` reported fixed in 4.0.3; still test against actual dependencies |

Key points to remember:

- Spring Shell 3.1.x includes `ShellConversionServiceSupplier` to supply the shell-specific service.
- Spring Shell 4.x removes legacy annotations; use the new annotations in `org.springframework.shell.core.command.annotation`.
- The Spring Shell 4.0.3 release notes record a fix for custom converters not working with `@Command` annotations.
- Spring Boot property binding and Spring Shell command argument binding are two distinct conversion sites.
- When upgrading Spring Shell, re-run integration tests for custom converters.

## 14. Common Errors

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Command receives default type or reports converter not found | Converter is not registered in the service used by the shell | Check converter bean and the shell-specific service |
| `ConversionService.canConvert()` returns `true`, yet command still fails | Testing a different service from the shell's service | Use `ShellTestClient` to test the real pipeline |
| Converter works with legacy annotations but not `@Command` | Version difference or integration bug | Verify Spring Shell 4.0.3 or later |
| Boot binds property successfully, yet command cannot convert | Two different conversion pipelines | Check shell supplier and command adapter |
| Converter throws cryptic errors | Missing normalization or unhandled bad input | Throw `IllegalArgumentException` with a clear message |
| Conversion triggers database queries | Converter contains business logic | Move lookup to the service |
| Collection does not convert as expected | Missing element converter or generic metadata | Check `TypeDescriptor` and collection converter |
| Converter behaves inconsistently across concurrent commands | Converter holds mutable state or is not thread-safe | Design the converter to be stateless |
| Inconsistent date-time formats | Unspecified input format or locale | Use a converter/formatter with an explicit format |
| `@ConfigurationPropertiesBinding` used, yet shell ignores converter | Annotation belongs to property binding pipeline | Register and test against the shell conversion pipeline |

## 15. Hands-On Exercise: Converting ProjectId in a Command

Build a Spring Shell application with a `ProjectId` domain type and command:

~~~text
project show --id 1042
~~~

Requirements:

1. Create `ProjectId` as a record or value object.
2. Create `Converter<String, ProjectId>`.
3. Register the converter as a Spring bean.
4. Declare a command taking a `ProjectId` parameter.
5. Verify valid values convert properly.
6. Verify non-numeric strings produce a clear conversion error.
7. Verify ID `0` or negative numbers are rejected.
8. Delegate project lookup to `ProjectService`.
9. Write unit tests for the converter.
10. Write shell integration tests to verify the real pipeline.

Expected scenario:

~~~text
shell:> project show --id 1042
Project ID: 1042

shell:> project show --id abc
Project ID must be a positive integer

shell:> project show --id 0
Project ID must be greater than zero
~~~

Then run the same tests on the Spring Shell version your project uses. If upgrading from 3.x to 4.x, update annotations and re-verify custom converters on version 4.0.3 or later.

## 16. Checklist for Integrating ConversionService

- [ ] Identify source and target types needing conversion.
- [ ] Prefer `Converter<S, T>` when there is only one type pair.
- [ ] Choose `ConverterFactory` for a family of target types.
- [ ] Only use `GenericConverter` when multiple type pairs or `TypeDescriptor` are required.
- [ ] Keep converters stateless, thread-safe, and free of I/O.
- [ ] Register converters properly in the `ApplicationContext`.
- [ ] Identify the shell-specific conversion service for your Spring Shell version.
- [ ] Do not assume Boot's `conversionService` and the shell conversion service are the same instance.
- [ ] Distinguish conversion, validation, and business logic.
- [ ] Verify custom converters through command integration tests.
- [ ] Verify behavior with the version's exact annotation model.
- [ ] Check release notes when upgrading Spring Shell.
- [ ] For Spring Shell 4.x, verify custom converters on 4.0.3 or later.

## 17. Conclusion

`ConversionService` is Spring Framework's unified API for converting values between types. The `Converter`, `ConverterFactory`, `GenericConverter`, and `ConditionalGenericConverter` SPIs let you extend conversion capabilities when commands accept business domain types.

Spring Shell uses conversion while binding options and arguments to method parameters. In Spring Shell 3.x, `ShellConversionServiceSupplier` and argument resolvers are the key integration points. In Spring Shell 4.x, the method command adapter receives `ConfigurableConversionService`; release 4.0.3 fixed the bug where custom converters did not work with `@Command` annotations.

The critical practice is to verify the exact service Spring Shell actually uses. Having a converter bean present or confirming another `ConversionService` in Spring Boot works is not enough to prove the command runtime works. Verify through shell integration tests, keep converters focused on conversion, and leave validation and business logic in their proper layers.

## References

- [Spring Framework Reference: Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
- [Spring Shell 3.0 Reference: Customizing Arguments Conversion](https://docs.spring.io/spring-shell/docs/3.0.0-M1/site/reference/htmlsingle/)
- [Spring Shell 3.1 API: ShellConversionServiceSupplier](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/config/ShellConversionServiceSupplier.html)
- [Spring Shell 3.1 API: SpringShellAutoConfiguration](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/boot/SpringShellAutoConfiguration.html)
- [Spring Shell 3.1 API: AbstractArgumentMethodArgumentResolver](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/support/AbstractArgumentMethodArgumentResolver.html)
- [Spring Shell 3.1 API: OptionMethodArgumentResolver](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/annotation/support/OptionMethodArgumentResolver.html)
- [Spring Shell 3.1 API: CommandParser](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandParser.html)
- [Spring Shell 4.0.3 API: Command annotations](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/package-summary.html)
- [Spring Shell 4.0.3 API: MethodInvokerCommandAdapter](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html)
- [Spring Shell 4.0.3 release notes](https://github.com/spring-projects/spring-shell/releases)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Boot 3.1.3 Reference: Properties Conversion](https://docs.spring.io/spring-boot/docs/3.1.3/reference/htmlsingle/)
