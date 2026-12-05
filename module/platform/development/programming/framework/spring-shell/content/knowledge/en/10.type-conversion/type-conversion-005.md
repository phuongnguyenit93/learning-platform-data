# Converting Elements of Arrays or Collections

A command can accept multiple values of the same kind, such as a list of deployment tags, user IDs, or file paths. Users enter these values as text, while the handler typically needs an array or `Collection` containing converted Java objects. Spring Shell works with Spring's type conversion system to handle this.

The key point is that an element converter can be reused when Spring converts an entire array or collection. For example, if the application has a `Converter<String, Tag>`, Spring's `DefaultConversionService` can apply that converter to each element when converting `String[]` to `Tag[]` or `List<String>` to `List<Tag>`. This lesson moves from array-accepting commands in Spring Shell 3.4 to converting collections with explicit element types using `TypeDescriptor`.

## 1. Separating Command-Line Parsing from Type Conversion

When a user runs the command:

```text
deploy --tag stable candidate release-2026
```

two distinct tasks occur:

1. **Parsing:** identifying the command, the `--tag` option, and the three tokens `stable`, `candidate`, and `release-2026`.
2. **Type conversion:** converting each text token into the Java type required by the command parameter.

If the command accepts `String[]`, the values remain strings. If the command accepts `Tag[]`, the system must convert each string into a `Tag` object. Arity or how the parser collects tokens decides how many elements exist; `ConversionService` decides how to turn each element into the target type.

Overview of the conversion flow:

```mermaid
flowchart TD
    A[Text tokens from command line] --> B[Parser builds value list]
    B --> C[ConversionService receives source and target types]
    C --> D[Converter converts each element]
    D --> E[Array or Collection with Java element type]
    E --> F[Command processes converted data]
```

Do not merge these two responsibilities into a string-handling function inside the command. When kept separate, the converter can be reused across other commands and tested independently.

## 2. How Does Spring Shell Accept Arrays?

In the Spring Shell 3.4 documentation, array types are supported for options. The simplest example is `String[]`:

```java
@ShellComponent
public class FileCommands {

    @ShellMethod(key = "inspect-files", value = "Display passed-in files")
    public String inspectFiles(
            @ShellOption(value = "--file", arity = 3) String[] files) {
        return Arrays.toString(files);
    }
}
```

With this configuration, the user can pass up to three values according to the declared arity. Spring Shell also supports declaring an array type in `CommandRegistration` via `.type(String[].class)`. For primitive element types, the Spring Shell documentation describes similar usage, such as `int[]` or `boolean[]`.

The example above uses the legacy `@ShellOption` to illustrate array declaration in the 3.x model. If the project uses the new annotation model of Spring Shell 3.x, options can be declared with `@Option` and an appropriate arity. Annotation syntax depends on the model in use; do not mix `@ShellOption` and `@Option` in the same example.

Note: the Spring Shell 3.4 documentation explicitly describes array types for options. Support for binding a `Collection<T>` parameter directly in a command should be verified against your project's exact API and version. The next section explains how Spring Framework converts collections when `ConversionService` has sufficient element type information.

## 3. Creating a Single-Element Converter

Suppose an application manages deployment tags. Each tag must be normalized to lowercase and contain only letters, digits, dots, underscores, or hyphens.

Create the domain type:

```java
public record Tag(String value) {

    @Override
    public String toString() {
        return value;
    }
}
```

Create a converter from one string to one `Tag`:

```java
import java.util.Locale;
import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class TagConverter implements Converter<String, Tag> {

    @Override
    public Tag convert(String source) {
        String value = source.trim().toLowerCase(Locale.ROOT);

        if (!value.matches("[a-z0-9][a-z0-9._-]{0,39}")) {
            throw new IllegalArgumentException(
                    "Tag may only contain lowercase letters, digits, dots, underscores, or hyphens");
        }

        return new Tag(value);
    }
}
```

`Converter<S, T>` defines a conversion from source type `S` to target type `T`. Here, `S` is `String` and `T` is `Tag`. A converter should have deterministic behavior, be safe under concurrent calls, and throw `IllegalArgumentException` when the source data is invalid.

Normalizing and checking tag syntax belongs in the converter because it is the rule for converting a text value into a `Tag` object. Context-dependent rules—such as whether the tag already exists in the system or whether the user is authorized to use that tag—still belong to the service or business validation.

## 4. Applying the Converter to Each Array Element

When `DefaultConversionService` converts an array of one element type to an array of another element type, the array converter delegates converting each individual element to the corresponding converter. Thus, you do not need a separate converter from `String[]` to `Tag[]` once `Converter<String, Tag>` is registered and the default array conversion mechanism is active.

Example using `DefaultConversionService` directly:

```java
import org.springframework.core.convert.support.DefaultConversionService;

DefaultConversionService conversionService = new DefaultConversionService();
conversionService.addConverter(new TagConverter());

String[] source = {" Stable ", "Candidate", "release-2026"};
Tag[] tags = conversionService.convert(source, Tag[].class);
```

The result is a `Tag` array with three elements:

```text
Tag("stable")
Tag("candidate")
Tag("release-2026")
```

Each element is converted individually by `TagConverter`. Element order in the array is preserved. If one element is invalid, conversion fails and `ConversionService` throws an exception rather than returning a target-typed array containing bad elements.

In a Spring Shell 3.x application, a custom converter can be declared as a bean so Shell's conversion system uses it. Example command accepting a `Tag[]` array:

```java
import java.util.Arrays;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeployCommands {

    @Command(command = "deploy")
    public String deploy(
            @Option(
                    longNames = "tag",
                    required = true,
                    arityMin = 1,
                    arityMax = 3)
            Tag[] tags) {

        return "Tags: " + Arrays.stream(tags)
                .map(Tag::value)
                .toList();
    }
}
```

User input:

```text
deploy --tag Stable Candidate release-2026
```

The command receives `Tag[]` instead of `String[]`. Spring Shell uses the element converter through Spring's conversion mechanism; for your application's specific configuration, write integration tests to verify that the converter bean is discovered and each token is converted properly.

## 5. Converting Each Element of a Collection

For generic collections, such as `List<String>` to `List<Tag>`, Java type erasure means `List.class` carries no `Tag` information at runtime. `ConversionService` needs `TypeDescriptor` to know the element types of both source and target collections.

Example:

```java
import java.util.List;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.support.DefaultConversionService;

DefaultConversionService conversionService = new DefaultConversionService();
conversionService.addConverter(new TagConverter());

List<String> source = List.of("Stable", "Candidate", "release-2026");

TypeDescriptor sourceType = TypeDescriptor.collection(
        List.class, TypeDescriptor.valueOf(String.class));
TypeDescriptor targetType = TypeDescriptor.collection(
        List.class, TypeDescriptor.valueOf(Tag.class));

@SuppressWarnings("unchecked")
List<Tag> tags = (List<Tag>) conversionService.convert(
        source, sourceType, targetType);
```

`sourceType` describes `List<String>`; `targetType` describes `List<Tag>`. Spring uses the `String -> Tag` element converter to convert each value in the collection. `TypeDescriptor.collection(...)` preserves the generic type metadata that a bare `List.class` cannot express.

When converting collections in application code, pass both source and target `TypeDescriptor` instances instead of calling `convert(source, List.class)`. A call passing only `List.class` cannot tell whether target elements should be `Tag`, `Integer`, or another type.

## 6. One Element Converter Works Across Multiple Containers

If the element conversion rule is the same, the converter does not need to know whether the element resides in an array or a collection. The same `TagConverter` can be used for:

| Source Type | Target Type | How to Use |
| --- | --- | --- |
| `String[]` | `Tag[]` | `conversionService.convert(source, Tag[].class)` |
| `List<String>` | `List<Tag>` | Use `TypeDescriptor.collection` on both sides |
| `Set<String>` | `Set<Tag>` | Use `TypeDescriptor.collection(Set.class, ...)` |
| String-element collection | `Tag`-element array | Describe source and target accurately with `TypeDescriptor` |

Example with `Set`:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.support.DefaultConversionService;

DefaultConversionService conversionService = new DefaultConversionService();
conversionService.addConverter(new TagConverter());

Set<String> source = new LinkedHashSet<>(
        List.of("stable", "candidate", "release-2026"));

TypeDescriptor sourceType = TypeDescriptor.collection(
        Set.class, TypeDescriptor.valueOf(String.class));
TypeDescriptor targetType = TypeDescriptor.collection(
        Set.class, TypeDescriptor.valueOf(Tag.class));

@SuppressWarnings("unchecked")
Set<Tag> tags = (Set<Tag>) conversionService.convert(
        source, sourceType, targetType);
```

Choose the container based on business requirements. `List` preserves order and allows duplicates; `Set` deduplicates elements using the element type's `equals`/`hashCode`. If input order matters, use `List` or an array. If deduplication is required, ensure the domain type defines equality according to business semantics.

## 7. When to Use `Converter`, `ConverterFactory`, or `GenericConverter`?

Spring provides several SPIs for extending conversion:

| SPI | Use When | Example |
| --- | --- | --- |
| `Converter<S, T>` | One specific source type and one specific target type | `String -> Tag` |
| `ConverterFactory<S, R>` | One source type can convert to multiple target types in the same hierarchy | `String -> Enum types` |
| `GenericConverter` | Need to handle multiple type pairs or need source/target `TypeDescriptor` metadata | Conversion depending on generic type or metadata |
| `ConditionalGenericConverter` | Converter only applies when a type or metadata condition is met | Only convert an ID type to an entity when target supports a finder |

Prefer `Converter` for simple element rules. If a family of target types shares the same parsing strategy, `ConverterFactory` avoids writing many similar converters. Only use `GenericConverter` when you need to inspect `TypeDescriptor`, support multiple type pairs, or depend on parameter metadata.

Do not write a `GenericConverter` just to convert elements of `List<String>` to `List<Tag>` if an element converter and default container converters already solve it. The simpler approach takes less code and leverages Spring's standard converters.

## 8. Registering Converters in a Spring Shell Application

In Spring Shell 3.x, argument conversion builds on Spring's type conversion mechanism. Spring Shell's conversion customization guide describes registering `Converter`, `ConverterFactory`, and `GenericConverter` beans in the application context for Shell to use.

Annotate the `TagConverter` from section 3 with `@Component` so Spring manages it and registers it in the application context. A converter can be reused across many command invocations. It must not hold mutable state per command call. If conversion requires looking up data, consider keeping pure syntax parsing separate from business services; avoid making network calls or running long transactions in a converter while the parser is binding parameters.

If an application completely replaces `ConversionService`, ensure all default converters the application still relies on are registered alongside custom converters. A custom conversion service missing standard converters can break previously working numeric, enum, or array conversions. In most cases, adding converters to the existing configuration is the better choice.

## 9. Converting a Collection from a Single Delimited Token

There are two different input styles:

```text
deploy --tag stable candidate release-2026
deploy --tags=stable,candidate,release-2026
```

In the first style, the parser collects multiple tokens for an option with appropriate arity; the element converter receives each string individually. In the second style, the parser receives a single token `stable,candidate,release-2026`. If you want to support comma-delimited syntax, the application must define an additional string-splitting rule.

Do not make `Converter<String, Tag>` interpret comma-separated strings if `Tag` is meant to represent a single tag. You can create a dedicated converter from a delimited string to a collection, provided you clearly define the delimiter, comma escaping, whitespace trimming, and empty elements. Example:

```java
import java.util.Arrays;
import java.util.List;
import org.springframework.core.convert.ConversionService;

public List<Tag> parseTagList(String input, ConversionService conversionService) {
    String[] values = input.split(",", -1);
    return Arrays.stream(values)
            .map(String::trim)
            .map(value -> conversionService.convert(value, Tag.class))
            .toList();
}
```

This example intentionally preserves empty elements using `split(",", -1)` so they can be detected and reported as errors rather than silently ignored. In production code, handle `null` and include the element index in error messages so users know which value is invalid.

## 10. Conversion Errors and Validation

When one element fails to convert, the entire container conversion can fail. For example, `release?` is invalid under `TagConverter`'s rules; Spring cannot build a `Tag` for that element.

Distinguish two kinds of checks:

- **Conversion:** can the text be represented as the target object? For example, can `release-2026` produce a valid `Tag`?
- **Business validation:** is the converted object permitted in the current context? For example, does the tag already exist, is deployment to production disallowed, or does it exceed a count limit?

A converter should throw `IllegalArgumentException` when input cannot be converted. Spring may wrap this error in a conversion exception such as `ConversionFailedException`. At the command boundary, translate the error into a user-friendly message and avoid printing stack traces for routine input mistakes.

For arrays or collections, the error message should identify the offending element if possible. When iterating through a list manually to convert it, you can include the element position in the message, such as `--tag element 2 is invalid`. Do not skip an invalid element and proceed with the rest if doing so changes the meaning of the operation.

## 11. Testing Element Conversion

Test the individual converter first, then test container conversion, and finally test the command through Spring Shell.

**Converter unit tests** verify normalization, valid values, and rejected values:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TagConverterTest {

    private final TagConverter converter = new TagConverter();

    @Test
    void normalizesTag() {
        assertEquals(new Tag("release-2026"), converter.convert(" Release-2026 "));
    }

    @Test
    void rejectsInvalidTag() {
        assertThrows(IllegalArgumentException.class,
                () -> converter.convert("release?2026"));
    }
}
```

**`ConversionService` unit tests** confirm that the element converter is applied to every element of arrays and collections. Also check ordering, duplicates, and cases where one element fails.

**Spring Shell integration tests** boot the application context, invoke the command taking `Tag[]` with multiple tokens, and verify the method receives the expected objects. Invoke it again with one invalid token to verify that a binding error is reported before business logic runs.

Suggested test matrix:

| Case | What to Verify |
| --- | --- |
| Empty array | Behavior matches arity and `required` settings |
| Single element | Converts into one valid object |
| Multiple elements | Each element is converted and order is preserved |
| Element with whitespace | Converter normalizes per contract |
| One malformed element | Whole binding fails with a helpful message |
| Generic collection | `TypeDescriptor` specifies the right target element type |
| Set with duplicate elements | Element type's equality determines the result |
| Concurrent converter calls | No shared state causes errors |

## 12. Common Errors

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Array receives raw strings instead of objects | Missing element converter or converter not registered | Register `Converter<String, T>` and test the conversion service |
| Single element converts, but array fails | Missing matching container converter or wrong target type declared | Use `DefaultConversionService` with default array/collection converters; verify target type |
| `List<Tag>` does not convert elements to the right type | Passing only `List.class`, losing generic element type | Use `TypeDescriptor.collection(...)` for source and target |
| Converter is not called by Spring Shell | Bean is not in application context or Shell's conversion service was replaced | Check component scan and conversion service setup for your version |
| One bad value breaks the whole list | One element cannot be converted | Report the offending element clearly; decide explicitly whether the operation may proceed |
| Duplicate elements disappear | Using `Set` instead of `List`, or domain type has colliding equality | Choose container per requirements and define appropriate `equals`/`hashCode` |
| Comma-separated list is not split | Parser receives the whole string as a single token | Write an explicit splitting rule or use multiple tokens with arity |

## 13. Comprehensive Practice Exercise

Build a `deploy` command that accepts multiple tags and converts each tag into a domain object:

1. Create an immutable `Tag` with a `value` property.
2. Write `TagConverter implements Converter<String, Tag>` to normalize and validate tag format.
3. Register the converter as a bean in the application context.
4. Create a Spring Shell 3.4 command accepting `Tag[]` via the `--tag` option with arity from one to three.
5. Run the command with one, two, and three tags; verify every element is converted.
6. Create a `List<String>` and use `ConversionService` with `TypeDescriptor` to convert it to `List<Tag>`.
7. Try an invalid tag in the middle of the list and inspect the error message.
8. Write unit tests for the converter, array/collection conversion tests, and command integration tests.

Once finished, you should be able to explain why an element converter is reusable for arrays and collections, why generic collections require `TypeDescriptor`, and why type conversion does not replace business validation.

## 14. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Flow distinction | Distinguish parser token collection from `ConversionService` type conversion |
| Converter | Able to write `Converter<String, T>` for a single element |
| Arrays | Able to convert `String[]` into an array of domain objects |
| Collections | Able to convert collections with generic element types using `TypeDescriptor` |
| Advanced converters | Know when `ConverterFactory` or `GenericConverter` is needed |
| Registration | Place converter in the application context and verify Spring Shell recognizes it |
| Errors | Handle malformed elements and report clear messages |
| Testing | Include converter unit tests, container tests, and command integration tests |

## References

- [Spring Shell 3.4.3 — Types](https://docs.spring.io/spring-shell/reference/3.4/options/types.html)
- [Spring Shell 3.x — Customizing Arguments Conversion](https://docs.spring.io/spring-shell/docs/3.0.0-M1/site/reference/htmlsingle/)
- [Spring Framework 6.2 — Spring Type Conversion](https://docs.spring.io/spring-framework/reference/6.2/core/validation/convert.html)
- [Spring Framework — `ConversionService` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/convert/ConversionService.html)
