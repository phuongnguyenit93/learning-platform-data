# Choosing Dependencies for JSON and Extended Formats

When using Jackson, choosing dependencies comes down to two questions: **which API does the application need to read/write data**, and **which data formats does it need**. JSON is already supported directly by Jackson Core and Jackson Databind; formats such as XML, YAML, CSV, CBOR, or Smile require their corresponding modules. Additionally, Java types like `LocalDateTime` or `Optional` have separate support modules, though those are datatype extensions rather than new formats.

Choosing the right dependencies keeps the classpath lean, prevents version conflicts, and makes explicit the data capabilities the application actually needs.

## 1. Understanding dependency layers in the Jackson ecosystem

Jackson is split into multiple modules. The three foundational modules most commonly encountered in JSON-processing applications are Core, Annotations, and Databind.

| Module | Maven artifact (Jackson 2.x) | Responsibility |
|---|---|---|
| Core | `com.fasterxml.jackson.core:jackson-core` | Reads and writes JSON as a token stream; provides parser, generator, and factory |
| Annotations | `com.fasterxml.jackson.core:jackson-annotations` | Provides annotations such as `@JsonProperty`, `@JsonIgnore`, `@JsonFormat` |
| Databind | `com.fasterxml.jackson.core:jackson-databind` | Maps between JSON and Java objects and provides the `JsonNode` tree model |

The common relationship can be visualized as follows:

```text
Application
   |
   +-- ObjectMapper / JsonNode
   |       |
   |       +-- jackson-databind
   |               |
   |               +-- jackson-core
   |               +-- jackson-annotations
   |
   +-- JsonParser / JsonGenerator (if using streaming directly)
           |
           +-- jackson-core
```

`jackson-databind` depends on Core and Annotations. Therefore, when only `ObjectMapper` is needed, declaring `jackson-databind` usually brings the required foundational modules into the dependency graph.

### 1.1. Choosing Databind for object-to-JSON mapping

This is the common choice for REST APIs, DTOs, JSON files, and inter-service messages.

```java
ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(user);
User restored = mapper.readValue(json, User.class);
```

Primary dependency:

```groovy
implementation("com.fasterxml.jackson.core:jackson-databind")
```

There is no need to look for a separate artifact named `jackson-dataformat-json` for normal cases. JSON is the baseline format supported by Jackson Core; Databind builds object mapping on top of that foundation.

### 1.2. Choosing Core when only the streaming API is needed

If an application processes large data token by token without needing to construct a full object graph or `JsonNode` tree, it can use Core directly.

```java
JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();
        // Process each token here
    }
}
```

Dependency:

```groovy
implementation("com.fasterxml.jackson.core:jackson-core")
```

Streaming enables sequential reading/writing and better memory control for certain workloads. In return, the application must manually drive token traversal and data mapping; there is no full data-binding experience like `ObjectMapper`.

### 1.3. When should Annotations be declared?

If the application uses Jackson annotations in source code, such as `@JsonProperty` or `@JsonIgnore`, the Annotations dependency is part of the API the source code references.

```groovy
implementation("com.fasterxml.jackson.core:jackson-annotations")
```

Once Databind is declared, Annotations is usually present as a transitive dependency. However, in projects that treat annotations as a direct source dependency, this artifact can be declared explicitly and have its version managed by the BOM. There is no need to mechanically add all three foundational artifacts if the application only uses `ObjectMapper`.

## 2. Dependencies for common Java types

Some Java data types require dedicated support modules so Jackson maps them with the right semantics.

| Need | Artifact (Jackson 2.x) | Notes |
|---|---|---|
| `java.time`: `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime` | `com.fasterxml.jackson.datatype:jackson-datatype-jsr310` | Provides `JavaTimeModule` |
| JDK 8 types such as `Optional`, `OptionalInt` | `com.fasterxml.jackson.datatype:jackson-datatype-jdk8` | Provides support for JDK 8 types |
| Constructor parameter names | `com.fasterxml.jackson.module:jackson-module-parameter-names` | Useful when data binding via parameterized constructors with corresponding metadata |
| Kotlin data classes, nullability, and Kotlin constructors | `com.fasterxml.jackson.module:jackson-module-kotlin` | Add only in Kotlin applications |

Example with Java Time:

```groovy
implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
```

In a plain Java application, register the module with the mapper:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

Jackson can then handle `java.time` types according to the module's rules. Disabling `WRITE_DATES_AS_TIMESTAMPS` in this example writes dates and times in text form rather than numeric/array form under the corresponding default configuration.

**A datatype module is not a dataformat module.** `jackson-datatype-jsr310` extends how `LocalDateTime` is mapped in JSON, YAML, or other formats that support data binding. It does not introduce a new file format.

## 3. Dependencies for extended formats

JSON is the default format. When you need to read/write another format, add the corresponding dataformat module and use that module's mapper or factory.

| Format | Artifact (Jackson 2.x) | Common API | Suitable use case |
|---|---|---|---|
| XML | `com.fasterxml.jackson.dataformat:jackson-dataformat-xml` | `XmlMapper` | System integrations using XML, documents with elements/attributes/namespaces |
| YAML | `com.fasterxml.jackson.dataformat:jackson-dataformat-yaml` | `YAMLMapper`, `YAMLFactory` | Configuration files or tree data that needs to be human-readable |
| CSV | `com.fasterxml.jackson.dataformat:jackson-dataformat-csv` | `CsvMapper`, `CsvSchema` | Tabular data with rows and columns |
| CBOR | `com.fasterxml.jackson.dataformat:jackson-dataformat-cbor` | `CBORFactory` | Compact binary representation following the CBOR data model |
| Smile | `com.fasterxml.jackson.dataformat:jackson-dataformat-smile` | `SmileFactory` | Binary representation following Jackson's Smile format |

### 3.1. XML

Add the XML module:

```groovy
implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-xml")
```

Use `XmlMapper`:

```java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();

String xml = xmlMapper.writeValueAsString(user);
User restored = xmlMapper.readValue(xml, User.class);
```

XML has concepts of elements, attributes, and namespaces. XML structure is not strictly equivalent to JSON objects, so specialized XML models may require dedicated annotations or configuration. Do not assume every JSON DTO automatically produces XML matching an external system's contract.

### 3.2. YAML

Add the YAML module:

```groovy
implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
```

Example:

```java
import com.fasterxml.jackson.dataformat.yaml.YAMLMapper;

YAMLMapper yamlMapper = new YAMLMapper();

String yaml = yamlMapper.writeValueAsString(user);
User restored = yamlMapper.readValue(yaml, User.class);
```

YAML is often chosen for configuration files or documents meant to be read and edited by humans. The YAML module carries a transitive YAML parser dependency; let the BOM manage compatible versions and only override the parser for a specific reason.

### 3.3. CSV

Add the CSV module:

```groovy
implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-csv")
```

CSV is a tabular format, so mapping must account for column schemas:

```java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;

CsvMapper csvMapper = new CsvMapper();

CsvSchema schema = csvMapper.schemaFor(User.class)
    .withHeader();

String csv = csvMapper.writer(schema)
    .writeValueAsString(users);
```

The schema determines column names and ordering, as well as whether a header row is written. CSV suits flat lists of records; nested structures or complex relationships must be transformed into an appropriate tabular model before writing.

### 3.4. CBOR and Smile

Both formats represent data in binary form. They are useful when a system needs a machine-readable format and does not require payloads to be opened in a plain text editor.

CBOR:

```java
import com.fasterxml.jackson.dataformat.cbor.CBORFactory;

ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());

byte[] bytes = cborMapper.writeValueAsBytes(user);
User restored = cborMapper.readValue(bytes, User.class);
```

Smile:

```java
import com.fasterxml.jackson.dataformat.smile.SmileFactory;

ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());

byte[] bytes = smileMapper.writeValueAsBytes(user);
User restored = smileMapper.readValue(bytes, User.class);
```

The corresponding dependencies are `jackson-dataformat-cbor` and `jackson-dataformat-smile`. Writer and reader must agree on the format; you cannot send CBOR or Smile bytes to a receiver expecting text JSON.

## 4. Declaring dependencies per build system

The examples below use Jackson 2.x Maven coordinates (`com.fasterxml.jackson.*`). Choose a version compatible with the JDK, framework, and remaining libraries in the application. Do not copy arbitrary version numbers into individual dependencies.

### 4.1. Maven: using the Jackson BOM

A BOM (Bill of Materials) manages a compatible set of versions for Jackson modules. A BOM does not add libraries to the application by itself; it only supplies versions for dependencies declared below it.

```xml
<properties>
    <jackson.version>2.x.y</jackson.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>${jackson.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- JSON object binding -->
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>

    <!-- Java Time types -->
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>

    <!-- YAML, add only if the application actually uses YAML -->
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
```

Replace `2.x.y` with a specific Jackson 2.x version selected by the project. When adding XML, CSV, CBOR, or Smile, declare the corresponding artifact without repeating the version if the BOM already manages it.

### 4.2. Gradle Groovy DSL: using the Jackson BOM

```groovy
def jacksonVersion = providers.gradleProperty("jacksonVersion").get()

dependencies {
    implementation(platform(
        "com.fasterxml.jackson:jackson-bom:${jacksonVersion}"
    ))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")

    // Add format modules only when needed
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
```

The version can be placed in `gradle.properties`:

```properties
jacksonVersion=2.x.y
```

Gradle `platform(...)` brings the BOM's version rules into dependency resolution. Jackson dependencies included in the BOM are aligned to the selected version set.

### 4.3. Spring Boot: prefer Boot's dependency management

When an application uses Spring Boot, the web starter typically already brings JSON/Jackson support into the dependency graph via its associated starters. For example:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")

    // Add only if the application needs XML mapping
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-xml")
}
```

In a project already using Spring Boot dependency management, let the BOM of the running Boot version manage Jackson modules. When adding a dataformat module, usually only the artifact needs to be declared without pinning an explicit version.

If the project uses Gradle native BOM support instead of the dependency management plugin, it can import the `spring-boot-dependencies` BOM for the Boot version in use. Do not simultaneously force multiple BOMs or declare manual versions without clearly understanding Gradle/Maven precedence rules.

Importantly, do not upgrade `jackson-databind` alone while `jackson-core`, `jackson-annotations`, and extension modules remain managed by a different version set. An application may compile yet fail at runtime due to incompatible APIs.

## 5. Distinguishing Jackson 2.x and Jackson 3.x when choosing coordinates

The dependency and import examples in this article illustrate the Jackson 2.x line, which uses `com.fasterxml.jackson.*` Maven coordinates and familiar Java packages such as `com.fasterxml.jackson.databind`.

Jackson 3.x is a separate major line, with namespace/package and artifact coordinate changes to `tools.jackson.*` in the corresponding modules. Therefore:

- Do not mix Jackson 2.x and Jackson 3.x dependencies in the same configuration as if they were modules of the same version.
- Choose a BOM belonging to the right major line and use artifacts/modules released for that major line.
- When upgrading major versions, read the migration guide and check the APIs, annotations, and datatype/dataformat modules the application uses.
- If Spring Boot or another framework manages Jackson, determine which major line the framework selects before adding new modules.

Class and package names in source code must also match the major line. Merely changing the version number while keeping all coordinates and imports unchanged may not suffice when moving from Jackson 2 to Jackson 3.

## 6. Choosing dependencies based on real needs

You can use the following decision table as a starting point:

| Need | Dependency to declare |
|---|---|
| Use `ObjectMapper` to read/write JSON | `jackson-databind` |
| Read/write JSON by tokens, no data binding needed | `jackson-core` |
| Source code directly uses Jackson annotations | `jackson-annotations` (usually already present transitively via Databind) |
| Handle `LocalDate`, `LocalDateTime`, `Instant` | `jackson-datatype-jsr310` |
| Handle JDK 8 `Optional` | `jackson-datatype-jdk8` |
| Read/write XML | `jackson-dataformat-xml` |
| Read/write YAML | `jackson-dataformat-yaml` |
| Read/write CSV | `jackson-dataformat-csv` |
| Read/write CBOR | `jackson-dataformat-cbor` |
| Read/write Smile | `jackson-dataformat-smile` |

A minimal setup for a REST API using JSON and Java date/time types may only need Databind along with the Java Time module. If the application only reads JSON as a stream, Core is a better fit. Add dataformat modules only when inputs/outputs belong to those formats.

Do not add every module just because "we might need it later." Each additional dependency expands the dependency graph, security update surface, and risk of version conflicts.

## 7. Inspecting the dependency graph and common mistakes

After declaring dependencies, confirm the actual versions selected by the build.

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-core --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson
```

When checking, pay attention to the following points:

1. Are `jackson-core`, `jackson-annotations`, `jackson-databind`, datatype, and dataformat modules on a compatible major line?
2. Does any framework or other library pull in a different Jackson version?
3. Does any manual version declaration unintentionally override the BOM?
4. Is the format module actually used via its corresponding mapper/factory?
5. Are dependency scopes right: source code using APIs typically needs `implementation` (Gradle) or the appropriate default scope in Maven; avoid leaving libraries needed at runtime in test scope only.

### Common configuration mistakes

**Adding only `jackson-core` while importing `ObjectMapper`.** `ObjectMapper` belongs to Databind. Add `jackson-databind` or use the Core API properly for streaming needs.

**Declaring multiple different versions manually.** For example, Databind on one version while Core or YAML is on another. Use the Jackson BOM or framework dependency management to align them.

**Already using a Spring Boot starter yet redundantly adding all of Jackson.** Inspect the dependency graph first; the starter may already supply Databind and foundational modules.

**Adding the YAML module yet still creating a default JSON mapper.** The dependency only puts the capability on the classpath; source code must use `YAMLMapper` or `YAMLFactory` to read/write YAML.

**Confusing datatype with dataformat.** The Java Time module supports types like `LocalDateTime`; the YAML module supports YAML syntax. The two modules address two different dimensions of extension and can be used together in the same application.

**Upgrading a single module to address a CVE or runtime error.** Review the advisory, framework version, and BOM before upgrading. Updating a single Jackson module can produce a version combination not tested together.

## 8. Selection principles

- Start from the API needed: streaming or object binding.
- Choose formats by data contract: JSON, XML, YAML, CSV, or a binary format.
- Add datatype modules when Java models contain types needing special support.
- Manage all Jackson versions through one BOM or the framework's BOM.
- Respect the major line used by the framework; do not mix Jackson 2.x and 3.x.
- Inspect the dependency graph and test reading/writing a representative payload for each format before moving into business flows.

Good dependency choices accurately reflect the capabilities an application needs, maintain consistent versions, and produce a classpath that is easy to understand and maintain.
