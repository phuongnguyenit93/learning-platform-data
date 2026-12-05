# Paths, URLs, UUIDs, and Types Requiring Conversion Capability Verification

Spring Shell commands receive command-line input as text tokens, then convert those tokens into the Java types of method parameters. Familiar types such as numbers, booleans, and enums typically have built-in converters. For types such as `Path`, `URI`, `URL`, or `UUID`, you need to know how Spring `ConversionService` supports them and verify against the exact Spring Shell configuration of your application.

The key point is not to infer that every Java class with a constructor or factory method is guaranteed to be convertible. Spring Framework provides a number of explicit converters plus a convention-based converter; a type like `Path` may require a dedicated converter. This article focuses on how to distinguish, verify, and add conversion for types commonly used when writing CLIs that manage files, resources, and identifiers.

## 1. Where Does Conversion Occur in the Command Flow?

When a user enters:

```text
artifact inspect "./reports/monthly report.csv" --id 9f3d7a2e-5b6c-4a10-8d91-1b2c3d4e5f60 --endpoint https://api.example.com/v1/items
```

Spring Shell processes it through these general steps:

1. The parser splits the command line into command path, arguments, and options. Quotes keep paths with spaces as a single token.
2. The command adapter determines which token binds to each `@Argument` or `@Option` parameter.
3. `ConversionService` converts the string into the Java type declared on the method.
4. If conversion succeeds, Spring Shell invokes the command method with the converted values.
5. If conversion fails, the command does not receive valid values; an error is reported to the user.

Conversion only transforms the data representation. Converting a string into a `Path` does not mean the file exists; converting into a `URI` or `URL` does not mean the server is reachable; converting into a `UUID` does not mean a record with that ID exists in the database.

## 2. Distinguishing `Path`, `URI`, `URL`, and `UUID`

These types represent different concepts:

| Java Type | Purpose | Representation Example |
|---|---|---|
| `java.nio.file.Path` | File or directory path on the filesystem | `./reports/monthly.csv` |
| `java.net.URI` | Resource identifier following URI syntax; may be relative or absolute | `https://example.com/api/items`, `urn:isbn:...` |
| `java.net.URL` | Resource address with a protocol capable of opening a connection via a protocol handler | `https://example.com/manual.pdf` |
| `java.util.UUID` | 128-bit unique identifier | `9f3d7a2e-5b6c-4a10-8d91-1b2c3d4e5f60` |

Do not use these types interchangeably. `Path` depends on the operating system and filesystem. `URI` describes an identifier; `URL` points to a location accessible via a protocol. `UUID` is a data identifier, not a filesystem path or network address.

## 3. What Does Spring `ConversionService` Provide?

Spring Framework provides `ConversionService` to perform type conversion at runtime. Its API lets you check convertibility and execute conversion:

```java
boolean canConvert(Class<?> sourceType, Class<?> targetType);
<T> T convert(Object source, Class<T> targetType);
```

`DefaultConversionService` registers common converters, including converters for numbers, booleans, enums, collections, and `UUID`. It also registers `ObjectToObjectConverter`, a convention-based converter. This converter can locate:

- A non-static method on the source named `to` followed by the target type name, e.g., `toTargetType()`.
- A static factory method `valueOf(sourceType)`, `of(sourceType)`, or `from(sourceType)` on the target type.
- A constructor on the target type taking exactly one parameter of the source type.

Convention-based rules allow some Java types to be converted without writing a dedicated converter. However, they do not automatically understand every JDK factory API. For instance, a factory method with a varargs parameter is not equivalent to a factory taking a single `String` under this method-lookup rule.

## 4. Comparing Conversion Capability for Each Type

With Spring Framework 7 paired with the Spring Boot 4 and Spring Shell 4 lines, you can use the following table as a starting point. The final answer still needs to be verified against the application's actual shell `ConversionService`, because an application may add or replace converters.

| Target Type | Available Mechanism | Practical Conclusion |
|---|---|---|
| `UUID` | Explicit converter `StringToUUIDConverter` | Supported by default in `DefaultConversionService`; string must be valid for `UUID.fromString` |
| `URI` | Constructor `URI(String)` discovered by `ObjectToObjectConverter` | Convertible by convention; string must obey URI syntax |
| `URL` | Constructor `URL(String)` may be discovered by `ObjectToObjectConverter` | Convertible by convention, but this constructor is deprecated since JDK 20; prefer parsing `URI` and calling `toURL()` |
| `Path` | `Path.of(String, String...)` is a varargs factory on the `Path` interface | Do not assume a default converter converts `String` to `Path`; register a dedicated converter for explicit behavior |
| `File` | Constructor `File(String)` | Convertible by convention; whether the file exists is a separate check |

Specifically, `UUID` is backed by a dedicated converter, whereas `URI` can rely on a convention-based constructor. `URL` can also match a convention-based constructor, but the JDK deprecated `URL` constructors in Java 20 and recommends parsing with `URI` and calling `URI.toURL()`. `Path` is an interface and its `Path.of` factory accepts a `String` plus a varargs array, so it does not match `ObjectToObjectConverter`'s rule for locating a factory taking a single `String` parameter.

Do not rely solely on a table to conclude which converters are active in your application. Call `canConvert(String.class, TargetType.class)` on the conversion service Spring Shell uses and try executing a command. That catches additional converters, custom configuration, and dependency version differences.

## 5. Checking Conversion Capability in Spring Shell

Spring Shell 4 provides `ShellConversionServiceSupplier` to supply the `ConversionService` dedicated to the shell. You can inject this supplier into a diagnostic bean to inspect target types before putting commands into service:

```java
import java.net.URI;
import java.net.URL;
import java.nio.file.Path;
import java.util.UUID;

import org.springframework.shell.config.ShellConversionServiceSupplier;
import org.springframework.stereotype.Component;

@Component
class ConversionDiagnostics {

    private final ShellConversionServiceSupplier supplier;

    ConversionDiagnostics(ShellConversionServiceSupplier supplier) {
        this.supplier = supplier;
    }

    void reportCapabilities() {
        var conversionService = supplier.get();

        System.out.println("Path: " + conversionService.canConvert(String.class, Path.class));
        System.out.println("URI:  " + conversionService.canConvert(String.class, URI.class));
        System.out.println("URL:  " + conversionService.canConvert(String.class, URL.class));
        System.out.println("UUID: " + conversionService.canConvert(String.class, UUID.class));
    }
}
```

`canConvert` only answers whether the service has a suitable converter for the source/target type pair. It does not confirm whether a specific input string is valid. For example, the service may be able to convert `String` to `URI`, yet `"not a uri with spaces"` still fails when conversion runs.

If you need to check a specific value, you can call `convert` and handle errors:

```java
try {
    URI uri = conversionService.convert(
            "https://example.com/api/items",
            URI.class);
} catch (RuntimeException ex) {
    // Record the unconvertible value and guide the user.
}
```

When testing commands, run the real application with the same starters and dependencies as the deployment environment. A manually instantiated `DefaultConversionService` in a unit test might not contain the exact converters registered for Spring Shell.

## 6. Adding a Converter for `Path`

When a command needs to receive paths as `Path`, register an explicit converter. The example below rejects blank strings and converts remaining strings via `Path.of`:

```java
import java.nio.file.Path;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
class StringToPathConverter implements Converter<String, Path> {

    @Override
    public Path convert(String source) {
        if (source == null || source.isBlank()) {
            throw new IllegalArgumentException("Path must not be blank");
        }
        return Path.of(source);
    }
}
```

Place the converter in a package discovered by the Spring Boot application's component scan so it becomes a bean. Spring Shell uses a dedicated `ConversionService` for binding command parameters; verify the converter is included in that service using `canConvert` and a test command. If the application supplies its own shell `ConversionService`, register the converter into that custom service.

The converter above only constructs a `Path` object. It does not call `Files.exists`, check read/write permissions, or create directories. Keep filesystem checks separate from conversion so the converter maintains a single responsibility.

## 7. Using `Path` in Commands

After registering the converter, you can declare `Path` directly on commands:

```java
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class FileCommands {

    @Command(name = "file inspect", description = "Inspect file")
    public String inspect(
            @Argument(index = 0, description = "File path") Path path) {
        if (!Files.exists(path)) {
            return "Not found: " + path;
        }
        if (!Files.isRegularFile(path)) {
            return "Path is not a regular file: " + path;
        }
        if (!Files.isReadable(path)) {
            return "Not readable: " + path;
        }
        return "Valid file: " + path.toAbsolutePath();
    }
}
```

Invoke the command with a relative path:

```text
file inspect ./reports/monthly.csv
```

If the path contains spaces, wrap the entire value in quotes:

```text
file inspect "./reports/monthly report.csv"
```

`Path.of` constructs paths according to the rules of the current operating system. Relative paths are resolved against the process working directory; you can use `toAbsolutePath()` to inspect the corresponding absolute path. `normalize()` only cleans up `.` and `..` segments syntactically; it does not verify that the path exists and does not touch the filesystem.

## 8. Using `URI` and `URL` Appropriately

`URI` is appropriate when you need to store or parse a resource identifier. It can be a relative URI, an opaque URI, or an absolute URI. `URL` represents an address tied to a protocol capable of accessing a resource. Since Java 20, `URL` constructors have been deprecated; the JDK API recommends parsing/constructing via `URI` and calling `URI.toURL()` when a `URL` object is needed.

Example command accepting a URI:

```java
import java.net.URI;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "endpoint inspect", description = "Inspect endpoint")
public String inspectEndpoint(
        @Option(longName = "uri", description = "URI to inspect") URI uri) {
    return "Scheme=" + uri.getScheme() + ", host=" + uri.getHost();
}
```

Command:

```text
endpoint inspect --uri https://api.example.com/v1/items
```

If a business method strictly requires a `URL`, register an explicit converter to avoid relying on the deprecated constructor:

```java
import java.net.MalformedURLException;
import java.net.URI;
import java.net.URL;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
class StringToUrlConverter implements Converter<String, URL> {

    @Override
    public URL convert(String source) {
        try {
            return URI.create(source).toURL();
        } catch (IllegalArgumentException | MalformedURLException ex) {
            throw new IllegalArgumentException("Invalid URL: " + source, ex);
        }
    }
}
```

Once the converter is registered in the shell `ConversionService`, the command can accept `URL`:

```java
import java.net.URL;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "endpoint open", description = "Inspect endpoint address")
public String inspectUrl(
        @Option(longName = "url", description = "URL to inspect") URL url) {
    return "Protocol=" + url.getProtocol() + ", host=" + url.getHost();
}
```

Verify that the URL has a scheme and host appropriate for your domain. Successful conversion only proves the string can form a URL; it does not send an HTTP request or verify DNS, TLS, or server availability. If you need to call the endpoint, do so in the business service using an HTTP client with timeouts, network error handling, and proper security policies.

For input URLs, consider using `URI` as the boundary type to validate syntax and scheme first, then calling `toURL()` when an actual `URL` is required. A URI can be relative, whereas converting a URI to a URL requires an absolute URI with a valid scheme.

## 9. Using `UUID` for Identifiers

Spring Framework provides a default converter from `String` to `UUID`. Example:

```java
import java.util.UUID;

import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;

@Command(name = "user show", description = "Show user by ID")
public String showUser(
        @Argument(index = 0, description = "User UUID") UUID userId) {
    return "User ID: " + userId;
}
```

Invoke the command:

```text
user show 9f3d7a2e-5b6c-4a10-8d91-1b2c3d4e5f60
```

If the string is not a valid UUID, conversion fails before the command method runs. Do not parse UUIDs manually using `substring` or splitting on hyphens; use the standard converter to validate formatting and produce consistent errors.

After conversion succeeds, you still need to check whether the ID exists in the system:

```java
User user = userService.findById(userId)
        .orElseThrow(() -> new UserNotFoundException(userId));
```

A syntactically valid UUID does not mean a corresponding record exists in the database.

## 10. Separating Conversion, Validation, and Resource Access

These three steps address different concerns:

| Step | Question | Example |
|---|---|---|
| Conversion | Can the string become the Java type? | Can `"..."` parse into a `UUID`? |
| Validation | Does the converted value satisfy input rules? | Is the path inside an allowed directory? Does the URI have scheme `https`? |
| Resource/business check | Does the resource exist or is the operation permitted? | Is the file readable? Does the UUID belong to the current user? Does the URL respond? |

For example, a string may convert to `Path` yet point to a non-existent file. A URI may be syntactically valid yet use a scheme forbidden by the application. A UUID may parse cleanly yet match no user. Do not lump all of these checks into a single converter.

With untrusted input, enforce additional business boundaries. Especially with file paths, if a command is only allowed to operate inside a root directory, normalize and verify the path after resolving it against that root. Checking `startsWith` on an unnormalized string alone can miss paths containing `..`.

## 11. Handling Conversion Errors Gracefully

When a converter rejects a value, the message should tell the user what data type or format is expected. In custom converters, throw `IllegalArgumentException` with a specific message instead of returning `null` for invalid input.

Example:

```java
@Override
public Path convert(String source) {
    if (source == null || source.isBlank()) {
        throw new IllegalArgumentException("Please enter a non-blank file path");
    }
    try {
        return Path.of(source);
    } catch (RuntimeException ex) {
        throw new IllegalArgumentException("Invalid path: " + source, ex);
    }
}
```

Do not catch every exception and return `null`. Returning `null` pushes the error down into the business layer and obscures the root cause. Preserve the original exception as the cause for logging and diagnostics when needed.

For URL/URI values, the message can ask for a specific scheme such as `https`. For UUIDs, it can instruct users to enter the standard UUID format. For `Path`, it can provide an example relative or absolute path matching the operating system.

## 12. Testing Conversion Capabilities

Test at two levels:

**Converter tests:** verify that valid strings produce the expected object, blank or malformed strings are rejected, and boundary inputs behave as intended.

**Spring Shell integration tests:** boot the application with the same starters and configuration as production, invoke the command using realistic input strings, and verify the method receives the right types and values. Integration tests catch converters that were not registered into the shell `ConversionService` even when standalone converter unit tests pass.

Suggested test cases:

| Type | Valid Input | Input to Reject or Check Separately |
|---|---|---|
| `Path` | `./reports/monthly.csv` | Blank string; path with spaces; non-existent file; path escaping allowed root directory |
| `URI` | `https://example.com/api` | Malformed URI; relative URI if domain requires absolute; disallowed scheme |
| `URL` | `https://example.com/file.csv` | Malformed URL; unsupported protocol; unreachable host (separate network check) |
| `UUID` | Standard UUID format | String missing character groups or containing invalid characters; valid UUID with no matching record |

Do not check network reachability in converter unit tests. Converters should perform deterministic conversion without side effects such as opening connections or reading files.

## 13. Hands-On Exercise

Build the `artifact inspect` command for an administration tool. The command takes a file path, an API endpoint, and an artifact ID.

1. Declare positional argument `Path artifactPath`.
2. Declare option `URI endpoint`.
3. Declare option `UUID artifactId`.
4. Use `ShellConversionServiceSupplier` to inspect `canConvert` for `String` to `Path`, `URI`, and `UUID`.
5. Register `Converter<String, Path>` and confirm the shell `ConversionService` picks up the converter.
6. Invoke the command with a path containing spaces, an HTTPS endpoint, and a valid UUID.
7. Try a malformed UUID and a URI containing unquoted/unencoded spaces.
8. Check file existence, read permissions, and root directory rules in the business layer.
9. Document which cases belong to conversion errors, validation errors, or resource access errors.

**Deliverables:** command source code, `Path` converter, `canConvert` output, test commands, and a table classifying errors across the three layers.

## 14. Checklist Before Using Special Data Types

- [ ] Chosen a Java type that accurately reflects the data concept: `Path`, `URI`, `URL`, or `UUID`.
- [ ] Checked `canConvert(String.class, TargetType.class)` on the actual shell `ConversionService`.
- [ ] Distinguished explicit converters from convention-based constructor/factory conversion.
- [ ] Registered a dedicated converter for `Path` if not already supported by the service.
- [ ] Converter rejects blank or malformed input with a clear message.
- [ ] Command-line values containing spaces are properly quoted.
- [ ] Checked URI or URL scheme/host against business requirements.
- [ ] Separated conversion from file existence, permission checks, and network calls.
- [ ] Verified in the business layer that a corresponding record exists for the UUID.
- [ ] Ran integration tests using the exact Spring Shell starter and runtime configuration.

## References

- [Spring Shell Reference Documentation — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell API — `ShellConversionServiceSupplier`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/config/ShellConversionServiceSupplier.html)
- [Spring Shell API — `MethodInvokerCommandAdapter`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html)
- [Spring Framework Reference — Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
- [Spring Framework API — `DefaultConversionService`](https://docs.spring.io/spring-framework/docs/7.0.0/javadoc-api/org/springframework/core/convert/support/DefaultConversionService.html)
- [Spring Framework source — `ObjectToObjectConverter`](https://github.com/spring-projects/spring-framework/blob/main/spring-core/src/main/java/org/springframework/core/convert/support/ObjectToObjectConverter.java)
- [Java API — `Path`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html)
- [Java API — `URI`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html)
- [Java API — `URL` (constructor deprecated; use `URI.toURL()`)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URL.html)
- [Java API — `UUID`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/UUID.html)
