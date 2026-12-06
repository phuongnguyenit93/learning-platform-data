# Identifying API Differences Before Using Examples from Another Version Line

A Jackson example may work properly with the version its author used yet fail to compile or produce different results when brought into a current project. The cause can lie in packages, Maven coordinates, class/method names, configuration style, exception types, or default values that changed between version lines.

With Jackson, it is especially important to distinguish **1.x, 2.x, and 3.x**. Jackson 1.x is the legacy line using the `org.codehaus.jackson` namespace; Jackson 2.x uses `com.fasterxml.jackson`; Jackson 3.x uses the `tools.jackson` namespace for most components. Jackson 3 is a major version with API changes and requires Java 17 or later. Therefore, you cannot take a 2.x code snippet, simply change the dependency version number to 3.x, and expect everything to work.

## 1. Start by identifying the exact project version

Before copying an example, answer three questions:

1. Which Jackson major version is the project using: 1.x, 2.x, or 3.x?
2. Where does the actual dependency come from: direct declaration, BOM, Spring Boot dependency management, or a library pulling it in transitively?
3. Which version was the example written for, and do the APIs it uses exist in the target version?

Do not infer the Jackson version solely from the Java or Spring Boot version. An application may receive Jackson through framework dependency management; another library may also bring Jackson into the dependency graph. Inspect the configuration and the dependencies resolved by Gradle/Maven.

### 1.1. Identifying via Maven coordinates

Modern lines can be quickly identified by groupId:

| Jackson line | Typical GroupId | Typical Java package |
|---|---|---|
| Jackson 1.x | `org.codehaus.jackson` | `org.codehaus.jackson...` |
| Jackson 2.x | `com.fasterxml.jackson.core` | `com.fasterxml.jackson...` |
| Jackson 3.x | `tools.jackson.core` | `tools.jackson...` |

With Jackson 3, dataformat modules typically use corresponding groupIds under `tools.jackson.dataformat`. There is one important exception: `jackson-annotations` remains on the 2.x line and keeps the group/package `com.fasterxml.jackson.core` / `com.fasterxml.jackson.annotation`. Therefore, you cannot mechanically replace every occurrence of `com.fasterxml.jackson` with `tools.jackson`.

Illustrative Gradle dependency examples selecting a version line. Replace `<2.x-version>` or `<3.x-version>` with the version/BOM the project has decided to use:

```groovy
// Jackson 2.x
dependencies {
    implementation platform("com.fasterxml.jackson:jackson-bom:<2.x-version>")
    implementation "com.fasterxml.jackson.core:jackson-core"
    implementation "com.fasterxml.jackson.core:jackson-databind"
}
```

```groovy
// Jackson 3.x
dependencies {
    implementation platform("tools.jackson:jackson-bom:<3.x-version>")
    implementation "tools.jackson.core:jackson-core"
    implementation "tools.jackson.core:jackson-databind"
}
```

A BOM keeps modules in the same Jackson ecosystem on compatible versions. Do not manually assign differing versions to `jackson-core`, `jackson-databind`, and extension modules without a clear reason. If Spring Boot or another platform already manages a BOM, check that management mechanism before adding a conflicting BOM.

### 1.2. Inspecting resolved dependencies

Declarations in `build.gradle` may not fully reflect runtime versions. Another library can pull Jackson in transitively; Gradle can also choose a different version after conflict resolution.

With Gradle, check:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To see why a dependency was selected, run `dependencyInsight` with the right configuration and module to check:

```bash
./gradlew dependencyInsight \
  --dependency jackson-core \
  --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson,tools.jackson
```

When reading the output, pay attention to both groupId and version. Looking solely at the artifact name `jackson-core` is insufficient because Jackson 2 and Jackson 3 both have artifacts with the same name yet different coordinates and packages.

## 2. Distinguishing differences between major versions

### 2.1. Jackson 1.x, 2.x, and 3.x have different namespaces

This is the first sign when a snippet cannot find a class:

```java
// Jackson 1.x
import org.codehaus.jackson.map.ObjectMapper;

// Jackson 2.x
import com.fasterxml.jackson.databind.ObjectMapper;

// Jackson 3.x
import tools.jackson.databind.ObjectMapper;
```

If an example uses `org.codehaus.jackson`, it belongs to the 1.x line. Do not arbitrarily rewrite imports one by one; find documentation or examples matching the major version your project uses.

From Jackson 2 to 3, many packages moved from `com.fasterxml.jackson` to `tools.jackson`. However, `jackson-annotations` remains an exception and certain Databind annotations also require separate handling. Inspect each annotation's package rather than running a bulk search-and-replace across the entire source tree.

### 2.2. Jackson 3 requires Java 17 or later

Jackson 3 sets a Java 17 baseline. If the project builds or runs on Java 8, 11, or any runtime below 17, switching dependencies to Jackson 3 will not be an isolated change. Evaluate upgrading the JDK and related libraries first.

A blog example might also use `var`, records, text blocks, or newer JDK APIs. Those syntax/API choices may require a higher Java version than Jackson's own baseline. Distinguish Jackson's own requirements from the requirements of the illustrative snippet itself.

### 2.3. Jackson 3 is not a binary-compatible upgrade of Jackson 2

Jackson 2.x can coexist alongside Jackson 3.x on the same classpath because they use different groupIds and packages. That helps incremental migration, but it does not mean objects from the two lines are directly interchangeable.

For example, a library accepting `com.fasterxml.jackson.core.JsonParser` will not automatically accept `tools.jackson.core.JsonParser`. Even though both represent a JSON parser, they are two distinct Java types. When a library's public API accepts/returns Jackson types, check which major version that library supports.

## 3. Identifying common API changes from Jackson 2 to 3

Jackson 3 removes deprecated APIs from the 2.x line, renames several classes/methods, and changes configuration style. The table below shows examples likely to surface when copying older code.

| Area | Jackson 2.x | Jackson 3.x |
|---|---|---|
| Core package | `com.fasterxml.jackson.core...` | `tools.jackson.core...` |
| Databind package | `com.fasterxml.jackson.databind...` | `tools.jackson.databind...` |
| JSON factory | `com.fasterxml.jackson.core.JsonFactory` | `tools.jackson.core.json.JsonFactory` |
| Field name token | `JsonToken.FIELD_NAME` | `JsonToken.PROPERTY_NAME` |
| Reading token text | `parser.getText()` | `parser.getString()` |
| Current field name | `parser.getCurrentName()` | `parser.currentName()` |
| Parser location | `getCurrentLocation()` / `getTokenLocation()` | `currentLocation()` / `currentTokenLocation()` |
| Field name when writing | `generator.writeFieldName(name)` | `generator.writeName(name)` |
| Writing POJO from generator | `generator.writeObject(value)` | `generator.writePOJO(value)` |
| Root exception | `JsonProcessingException` | `JacksonException` |
| Read exception | `JsonParseException` | `StreamReadException` |
| Write exception | `JsonGenerationException` | `StreamWriteException` |

The new names reflect how Jackson 3 standardizes terminology around properties and separates general streaming APIs from JSON-specific implementations. When encountering a mismatched name, consult the migration guide and Javadoc for the exact version rather than guessing replacement names.

### 3.1. Parser example in Jackson 2.x

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.IOException;

public class Jackson2ReadExample {
    public void read(String json) throws IOException {
        JsonFactory factory = new JsonFactory();

        try (JsonParser parser = factory.createParser(json)) {
            JsonToken token;
            while ((token = parser.nextToken()) != null) {
                if (token == JsonToken.FIELD_NAME) {
                    System.out.println("Name: " + parser.getCurrentName());
                } else if (token == JsonToken.VALUE_STRING) {
                    System.out.println("Value: " + parser.getText());
                }
            }
        }
    }
}
```

### 3.2. Same operation in Jackson 3.x

```java
import tools.jackson.core.JsonParser;
import tools.jackson.core.JsonToken;
import tools.jackson.core.json.JsonFactory;

import java.io.IOException;

public class Jackson3ReadExample {
    public void read(String json) throws IOException {
        JsonFactory factory = JsonFactory.builder().build();

        try (JsonParser parser = factory.createParser(json)) {
            JsonToken token;
            while ((token = parser.nextToken()) != null) {
                if (token == JsonToken.PROPERTY_NAME) {
                    System.out.println("Name: " + parser.currentName());
                } else if (token == JsonToken.VALUE_STRING) {
                    System.out.println("Value: " + parser.getString());
                }
            }
        }
    }
}
```

Both examples serve the same purpose while using the right packages, tokens, and accessors for each line. `try-with-resources` remains useful for closing the parser and related resources. Declaring `throws IOException` in the example may still be needed for stream closing; do not assume all JDK I/O errors disappear just because Jackson-thrown exceptions became unchecked.

### 3.3. Property writing example

In Jackson 2.x, property names are commonly written using `writeFieldName()`:

```java
// Jackson 2.x
generator.writeStartObject();
generator.writeFieldName("name");
generator.writeString("An");
generator.writeEndObject();
```

In Jackson 3.x, the API uses `writeName()`:

```java
// Jackson 3.x
generator.writeStartObject();
generator.writeName("name");
generator.writeString("An");
generator.writeEndObject();
```

Not only the method name, the `JsonGenerator` import must also match the Jackson line provided by the dependency.

## 4. Differences in configuration and object lifecycle

### 4.1. Factory and mapper in Jackson 2.x

In Jackson 2.x, `JsonFactory` or `ObjectMapper` can be configured directly via mutator methods. Builders appeared on some APIs in 2.x versions, yet objects retained direct configuration methods for backward compatibility.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = new JsonFactory();
factory.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);

ObjectMapper mapper = new ObjectMapper(factory);
mapper.findAndRegisterModules();
```

This is the style of example that can appear in 2.x documentation. Before using it, still verify the exact version because several methods were deprecated in later minor releases of the 2.x line.

### 4.2. Factory and mapper in Jackson 3.x

In Jackson 3, `JsonFactory` and `ObjectMapper` are designed to be immutable. Configuration must be completed via builders before creating the instance:

```java
import tools.jackson.core.StreamReadFeature;
import tools.jackson.core.json.JsonFactory;
import tools.jackson.databind.json.JsonMapper;

JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

JsonMapper mapper = JsonMapper.builder(factory)
        .build();
```

Once built, do not reconfigure the instance using legacy setters/enable/disable calls. If a different configuration is needed, create a new instance from a builder or use `rebuild()` to obtain a builder initialized from the current configuration.

Jackson 3 still allows `new ObjectMapper()` in some situations, yet `JsonMapper.builder().build()` is the recommended way to initialize a JSON mapper. When working with specific formats such as YAML or XML, use the corresponding mapper subtype instead of passing another format's factory to a generic `ObjectMapper` constructor.

### 4.3. Feature enums also changed

In Jackson 2.x, older code may enable features directly from `JsonParser.Feature` or `JsonGenerator.Feature`. Jackson 3 splits shared stream features from JSON-specific features:

| Jackson 2.x | Jackson 3.x |
|---|---|
| `JsonParser.Feature` | `StreamReadFeature` and `JsonReadFeature` |
| `JsonGenerator.Feature` | `StreamWriteFeature` and `JsonWriteFeature` |

When migrating a configuration, determine whether the feature belongs to general stream behavior or JSON-specific syntax. Not every legacy constant has a one-to-one corresponding name or location. Cross-check Javadoc/migration guide for each constant before editing.

## 5. Exceptions and error handling can make old examples unsuitable

Jackson 2.x uses `JsonProcessingException` as the base exception for JSON processing errors. This type is a checked exception because it extends `IOException`; many examples declare `throws JsonProcessingException` or catch it explicitly.

In Jackson 3, the base exception is renamed to `JacksonException`, and exceptions thrown by Jackson are unchecked (`RuntimeException`). Several common types were renamed:

| Jackson 2.x | Jackson 3.x |
|---|---|
| `JsonProcessingException` | `JacksonException` |
| `JsonMappingException` | `DatabindException` |
| `JsonParseException` | `StreamReadException` |
| `JsonGenerationException` | `StreamWriteException` |

This affects method signatures and `catch` blocks:

```java
// Jackson 2.x: JsonProcessingException is a checked exception
try {
    mapper.readValue(json, MyDto.class);
} catch (JsonProcessingException ex) {
    // handle JSON error
}
```

```java
// Jackson 3.x: JacksonException is an unchecked exception
try {
    mapper.readValue(json, MyDto.class);
} catch (JacksonException ex) {
    // can still catch specific errors or the root Jackson exception
}
```

Jackson 3 does not force declaring `throws JacksonException`. However, do not automatically delete all `throws IOException` or `catch (IOException)`: JDK I/O APIs and stream-closing operations can still raise their own I/O errors. Distinguish Jackson exceptions from data-source/destination exceptions.

## 6. Compiling does not guarantee identical results

Differences across version lines are not limited to class or method names. Jackson 3 changes several default configurations. Code may compile cleanly yet produce different serialization/deserialization outcomes.

Notable changes to verify when moving from 2.x to 3.x:

| Setting | Jackson 2.x | Jackson 3.x | Possible visible impact |
|---|---|---|---|
| `FAIL_ON_UNKNOWN_PROPERTIES` | Enabled by default | Disabled by default | JSON with unknown fields may be accepted instead of failing |
| `FAIL_ON_TRAILING_TOKENS` | Disabled by default | Enabled by default | Trailing content after a JSON value may be rejected |
| `FAIL_ON_NULL_FOR_PRIMITIVES` | Disabled by default | Enabled by default | `null` for primitive properties like `int` may cause deserialization to fail |
| `WRITE_DATES_AS_TIMESTAMPS` | Enabled by default | Disabled by default | Dates/times may be written as strings instead of timestamps |
| `SORT_PROPERTIES_ALPHABETICALLY` | Disabled by default | Enabled by default | Property order when serializing POJOs may change |

These settings mainly belong to Jackson Databind. They demonstrate why runtime behavior must be verified, not just compilation. In particular, do not depend on property ordering in JSON unless that ordering is specified via explicit configuration or annotations.

When an application relies on legacy behavior, reconfigure it intentionally and write tests for actual JSON contracts. Do not blindly re-enable all old defaults without knowing which data each change affects.

## 7. Watch out for annotation packages when migrating to Jackson 3

This is an exception that easily causes subtle bugs.

- `@JsonProperty`, `@JsonFormat`, and annotations in `jackson-annotations` continue using the `com.fasterxml.jackson.annotation` package.
- Certain Databind annotations such as `@JsonSerialize`, `@JsonDeserialize`, `@JsonNaming`, and `@JsonPOJOBuilder` also have imports under `com.fasterxml.jackson.databind.annotation` per migration guidance.

If the classpath still contains `jackson-databind` 2.x as a transitive dependency, some legacy annotation imports may let source code compile while Jackson 3 does not recognize the annotations as expected. Therefore, after migration, inspect the dependency tree and confirm which module actually processes each annotation.

Do not run a global search-and-replace from `com.fasterxml.jackson` to `tools.jackson` and conclude migration is finished. The safe approach is to update dependencies, check packages by annotation type, and run serialization/deserialization tests on key DTOs.

## 8. Process for checking an example found online

When encountering a code snippet in a blog post, Stack Overflow, video, or old documentation, follow this sequence:

1. **Find the example's version.** Check Maven coordinates, imports, README, `pom.xml`, `build.gradle`, or environment notes in the article. If no version is given, treat it as unverified.
2. **Cross-check the project version.** Inspect direct dependencies, BOMs, and transitive dependencies with `dependencies` or `dependencyInsight`.
3. **Compare packages/imports.** Identify 1.x, 2.x, or 3.x namespaces. For Jackson 3, note the new location of `JsonFactory` and annotation exceptions.
4. **Verify API names.** Cross-check tokens, methods, feature enums, and exceptions against Javadoc for the exact version.
5. **Verify configuration style.** Check whether objects are still mutable or must be built via builders. Check whether configuration is mutated after an instance has been shared.
6. **Verify JDK and module requirements.** Ensure the runtime meets the library's baseline and extension modules match the same major line.
7. **Check behavioral changes.** Compare defaults affecting input/output JSON, especially unknown properties, trailing tokens, nulls for primitives, dates/times, and property ordering.
8. **Run a minimal example in the real project.** Compile against resolved dependencies, run a representative input, and inspect output/exceptions before adopting the approach in business flows.

If an article specifies no version and it cannot be determined from code, look for an alternative example with an explicit version. Do not change multiple APIs simultaneously by guesswork, as it becomes hard to tell which change is actually necessary.

## 9. Reading errors to isolate version mismatches

| Symptom | Possibility to check |
|---|---|
| `package com.fasterxml.jackson... does not exist` | 2.x dependency is missing from compile classpath, or example uses a different namespace than current dependencies |
| `package tools.jackson... does not exist` | 3.x example is being used with 2.x dependencies, or 3.x dependencies are not added properly |
| `cannot find symbol: FIELD_NAME` | Example uses a Jackson 2.x token in Jackson 3.x code; check `PROPERTY_NAME` |
| `cannot find symbol: getText()` | Older example uses an accessor replaced by `getString()` in Jackson 3 |
| `cannot find symbol: writeFieldName()` | Check Jackson 3's property-name writing API `writeName()` |
| Builder/setter-related errors | Possibly applying 2.x mutable configuration to 3.x immutable objects |
| Exception not caught the old way | Check new exception classes and checked/unchecked changes |
| Code compiles yet JSON differs | Check default configuration and actual loaded modules/annotations |

Compiler messages are only a starting point. For runtime errors, inspect the stack trace, actual versions of individual modules, and input/output data to pinpoint the cause.

## 10. References to cross-check

Prefer the Jackson project's own documentation and Javadoc matching the resolved dependencies:

- [Jackson Project — version lines and releases](https://github.com/FasterXML/jackson): distinguish 2.x and 3.x branches, release status, and component repositories.
- [Jackson 2.x to 3.x Migration Guide](https://github.com/FasterXML/jackson/blob/main/jackson3/MIGRATING_TO_JACKSON_3.md): packages/groupIds, removed APIs, renames, builders, exceptions, and default changes.
- [Jackson Release 3.0](https://github.com/FasterXML/jackson/wiki/Jackson-Release-3.0): overview of major changes and compatibility items.
- [Javadoc Jackson Core 2.22](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.22.0/index.html) and [Javadoc Jackson Core 3.2](https://javadoc.io/doc/tools.jackson.core/jackson-core/3.2.0/index.html): check exact packages, methods, and enums for each line.

Javadoc for the latest branch does not automatically describe APIs in an older dependency. If a project uses 2.15, open Javadoc 2.15; if using 3.0, open Javadoc 3.0. Choosing the right documentation version is part of reading examples responsibly.

## 11. Key takeaways

When using a Jackson example from another version line, identify the version first before adapting the code. Check dependencies, packages, APIs, configuration style, exceptions, and default behavior together. Jackson 2 and 3 can coexist on the classpath, yet their Java types, APIs, and behavioral contracts cannot be treated as direct substitutes. An example is only truly suitable once cross-checked against resolved dependencies and run in the project's environment.
