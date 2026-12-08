# Copying, Filtering, and Substituting Values in Resource Files

A Java application typically needs many files alongside source code: `application.properties`, YAML files, HTML templates, XML files, localized messages, schemas, images, public certificates, or sample data. These files are called **resources**. During a build, the build tool usually copies resources from source directories into an output directory so the compiler, test runner, or application can find them on the classpath.

In some projects, resource contents must vary by version or environment. For instance, a configuration file might contain the application version, environment name, service URL, or a feature toggle flag. The build tool can perform **resource filtering**: reading text files, replacing placeholders with configured values, and writing the result to the output directory.

Three operations should be distinguished:

1. **Copy:** transfers files from a source directory to an output directory, usually preserving contents and relative layout.
2. **Filter:** processes file contents during copying, such as substituting placeholders or stripping/transforming content according to rules.
3. **Value substitution (token/property expansion):** locates placeholders such as `${app.version}` or `@app.version@` and replaces them with values provided by the POM, Gradle build, filter files, or configuration variables.

Filtering is very useful for text files, yet must be configured intentionally. If applied to images, JARs, fonts, or binary files, the tool can corrupt the data. If placeholders meant for the framework to resolve at runtime are accidentally replaced, the application can also malfunction.

## 1. Where Do Resources Live in a Java Project?

In the standard layout of Maven and the Gradle Java Plugin, resources are organized by source set:

```text
my-app/
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build output/
```

`src/main/resources` holds application resources. `src/test/resources` holds resources used only during testing, such as test configuration files, sample JSON, or fixture data.

The build tool typically copies and processes them into corresponding output directories:

| Tool | Main resources | Test resources |
|---|---|---|
| Maven | `target/classes` | `target/test-classes` |
| Gradle Java Plugin | `build/resources/main` | `build/resources/test` |

These output directories are placed onto the corresponding classpaths. When the application calls `ClassLoader.getResource(...)` or `Class.getResourceAsStream(...)`, the JVM can find resources copied onto the classpath.

### 1.1. Relative Paths Are Preserved

For example, if a project has:

```text
src/main/resources/
├── application.properties
├── config/
│   └── logging.xml
└── templates/
    └── welcome.html
```

then after processing, the output typically has the structure:

```text
target/classes/ or build/resources/main/
├── application.properties
├── config/
│   └── logging.xml
└── templates/
    └── welcome.html
```

The `src/main/resources` directory is the resource root. When accessed via a classloader, the path is typically `application.properties`, `config/logging.xml`, or `templates/welcome.html`, without the `src/main/resources` prefix.

Example reading a properties file from the classpath:

```java
import java.io.InputStream;
import java.util.Properties;

public class AppSettings {
    public Properties load() throws Exception {
        Properties properties = new Properties();
        try (InputStream input = getClass()
                .getClassLoader()
                .getResourceAsStream("application.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                    "application.properties was not found on the classpath"
                );
            }
            properties.load(input);
        }
        return properties;
    }
}
```

If a file is placed in the wrong directory or the copy task does not run, the application may fail to locate the resource even though the file exists in the source tree.

## 2. Copying Resources and Filtering Resources Are Two Different Tasks

Not every resource needs to be modified during the build.

| File type | Usually appropriate action | Reason |
|---|---|---|
| `application.properties` with version placeholder | Copy and filter | Text content needs value substitution |
| Configuration YAML with environment tokens | Copy and controlled filter | Config values injected at build or packaging time |
| HTML template with build tokens | Copy and filter if tokens belong to build | Can inject version or product name |
| PNG/JPEG, GIF, WebP images | Copy verbatim | Binary data |
| Fonts, PDF, JAR, ZIP files | Copy verbatim | Text filtering can break binary structure |
| Sample JSON files for tests | Usually copy verbatim | Sample contents must remain exact |
| Configuration JSON with explicit placeholders | Filter if needed | Process only designated files and tokens designed for the build |

Copying verbatim is the safe default for most resources. Enable filtering only on text files that truly require value substitution.

### 2.1. Filtering Is Not Runtime Template Processing

An HTML or YAML file may contain placeholders processed by a framework when the application runs. For example, Spring uses `${database.url}` syntax to read properties at runtime. If the build tool also filters every `${...}`, it may try to replace `database.url` during the build, even when that value only exists in the deployment environment.

Distinguish:

- **Build-time placeholder:** a value known during the build, such as the artifact version.
- **Runtime placeholder:** a value known only when the application runs, such as the production database URL.
- **Deployment-time placeholder:** a value substituted by the deployment system after the build, such as container environment variables or configuration systems.

Do not substitute every placeholder simply because the build tool supports filtering. Replace only tokens assigned to the build; leave intact any tokens meant for runtime or the deployment system.

## 3. A Typical Filtering Workflow

A resource processing step typically follows this flow:

```mermaid
flowchart TD
    A[Resource source files] --> B[Select files and patterns]
    B --> C{Filtering enabled?}
    C -->|No| D[Copy bytes unchanged]
    C -->|Yes| E[Read text using configured encoding]
    E --> F[Find configured tokens]
    F --> G[Replace with build properties]
    G --> H[Write processed resource]
    D --> I[Resource output directory]
    H --> I
    I --> J[Compile/package/run using classpath]
```

Key steps are selecting the right file set, deciding which files are filtered, choosing the encoding, and defining substitution value sources. If any of these are unclear, output may be mis-substituted or differ between developer machines and CI.

## 4. Tokens and Placeholders

A token is a placeholder marker in a text file. The build tool locates the token and replaces it with the corresponding value.

Common styles:

| Token style | Example | Common tools |
|---|---|---|
| `${property}` | `${project.version}` | Maven filtering; Gradle `expand` using Groovy-compatible template syntax |
| `@property@` | `@app.version@` | Maven Resources Plugin; Gradle `ReplaceTokens` when configured with `@` delimiter |
| Custom token | `@@APP_VERSION@@` | Can configure an appropriate filter or use a custom task |

No single syntax is interpreted identically by every tool and framework. Know whether a file is processed by Maven, Gradle, Ant, Spring, or a runtime template engine.

### 4.1. Source File Example

Suppose `src/main/resources/build-info.properties` contains:

```properties
app.name=Inventory Service
app.version=${app.version}
app.environment=@app.environment@
```

During the build, we want to replace `app.version` with the project version and `app.environment` with a configured value. The output file can become:

```properties
app.name=Inventory Service
app.version=2.3.0
app.environment=staging
```

The source file keeps its tokens so subsequent builds can produce outputs with different values. Do not modify the source file directly during each build.

### 4.2. Substitution Value Sources

Values can come from:

- project version and build metadata;
- properties declared in the POM or Gradle build;
- filter files managed alongside sources;
- Gradle/Maven command-line properties;
- profiles or build variants;
- environment variables mapped into properties;
- non-sensitive default values.

For sensitive data such as passwords, tokens, private keys, or credentials, do not embed them into packaged resources inside the artifact. Let a runtime secret manager or deployment configuration mechanism supply them at runtime.

## 5. Maven: Copying and Filtering Resources

Maven uses `src/main/resources` and `src/test/resources` by default for resources. The Maven Resources Plugin copies resources into the project's output directory. Filtering can be enabled with `<filtering>true</filtering>` per resource set.

### 5.1. Enabling Filtering for a Resource Set

Example in `pom.xml`:

```xml
<properties>
    <app.version>${project.version}</app.version>
    <app.environment>development</app.environment>
</properties>

<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
```

When filtering is enabled, the Maven Resources Plugin can substitute configured expressions with corresponding property values. For instance, a source file:

```properties
app.version=${app.version}
app.environment=${app.environment}
```

receives values from the POM. `project.version` is a built-in Maven property; custom properties can also be used.

### 5.2. Declaring Separate Filter Files

For environment-specific configuration, values can be placed in filter files:

```text
src/main/filters/
├── development.properties
├── staging.properties
└── production.properties
```

Example `src/main/filters/staging.properties`:

```properties
app.environment=staging
service.baseUrl=https://staging-api.example.test
feature.checkoutV2=true
```

Declare the filter file in the POM:

```xml
<build>
    <filters>
        <filter>src/main/filters/${deployment.environment}.properties</filter>
    </filters>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
```

The `deployment.environment` property must be provided from the POM, a profile, or the command line. Example run:

```bash
./mvnw package -Ddeployment.environment=staging
```

Maven will read values from the corresponding filter file. Ensure the filter file exists and contains no secrets. URLs, environment names, and feature flags can typically be included in artifacts; passwords and tokens cannot.

### 5.3. Using Maven Profiles to Select Environments

Profiles can be defined:

```xml
<profiles>
    <profile>
        <id>development</id>
        <properties>
            <deployment.environment>development</deployment.environment>
        </properties>
    </profile>
    <profile>
        <id>staging</id>
        <properties>
            <deployment.environment>staging</deployment.environment>
        </properties>
    </profile>
</profiles>
```

Run the staging profile:

```bash
./mvnw package -Pstaging
```

Profiles help choose sets of properties or build configuration. Understand that profiles can be activated by name, environment conditions, or settings configuration. Avoid having multiple profiles set the same property with unclear precedence.

### 5.4. Separating Filtered and Unfiltered Resources

Do not enable filtering for an entire directory if it contains images, fonts, archives, or binary data. You can split resource sets using `includes` and `excludes`.

Example: filter properties/YAML/HTML files while copying all other files verbatim:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
            <excludes>
                <exclude>**/*.properties</exclude>
                <exclude>**/*.yml</exclude>
                <exclude>**/*.yaml</exclude>
                <exclude>**/*.html</exclude>
            </excludes>
        </resource>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
            <includes>
                <include>**/*.properties</include>
                <include>**/*.yml</include>
                <include>**/*.yaml</include>
                <include>**/*.html</include>
            </includes>
        </resource>
    </resources>
</build>
```

The two resource sets partition the file set into two disjoint groups. This keeps unfiltered files intact and processes only the selected text files.

If the project has JSON or XML requiring filtering, add appropriate patterns. Do not add `**/*` to the filtered group without confirming all resources are tokenized text files.

### 5.5. Configuring Encoding

Set a consistent encoding, usually UTF-8:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

The Maven Resources Plugin uses the configured encoding for filtering. Inconsistent encoding can corrupt Vietnamese or non-ASCII characters when reading and writing resources. If there are properties files following special encoding conventions or files generated by other tools, verify the actual encoding of those files.

### 5.6. Default Delimiters and Custom Delimiters

The Maven Resources Plugin supports common delimiters such as `${...}` and `@...@`. Custom delimiters can be configured to avoid colliding with framework placeholders.

Example configuring only the `@` delimiter:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <delimiters>
            <delimiter>@</delimiter>
        </delimiters>
        <useDefaultDelimiters>false</useDefaultDelimiters>
    </configuration>
</plugin>
```

With this configuration, tokens such as `@app.version@` are substituted, while `${...}` syntax can be preserved for runtime because default delimiters are disabled. Apply this configuration consistently to the plugin execution processing resources.

### 5.7. Preserving Placeholders Intended for Runtime

Suppose `application.yml` contains:

```yaml
app:
  version: ${project.version}
database:
  url: ${DATABASE_URL}
  username: ${DATABASE_USERNAME}
```

We want the build to substitute `project.version`, while keeping `${DATABASE_URL}` and `${DATABASE_USERNAME}` for Spring or the runtime environment to resolve. If default filtering with `${...}` is used, Maven may try to process the runtime placeholders as well.

An easily controlled approach is using a distinct delimiter for the build, such as `@...@`:

```yaml
app:
  version: @project.version@
database:
  url: ${DATABASE_URL}
  username: ${DATABASE_USERNAME}
```

Then configure Maven to use only the `@` delimiter. The build replaces `@project.version@` while leaving `${DATABASE_URL}` and `${DATABASE_USERNAME}` untouched.

This clearly separates build-time tokens from runtime placeholders. Do not rely on the tool accidentally leaving unresolved placeholders intact; choose delimiters to avoid collisions by design.

## 6. Gradle: Copying and Filtering Resources

The Gradle Java Plugin provides `processResources` for the main source set and `processTestResources` for test resources. `processResources` typically copies from `src/main/resources` into `build/resources/main`.

### 6.1. Verbatim Copy

If you only need to copy files without modifying content, a `Copy` task can be used:

```kotlin
tasks.register<Copy>("copyDocumentationAssets") {
    from("src/main/resources/docs")
    into(layout.buildDirectory.dir("generated/docs"))
    include("**/*")
}
```

`from` specifies the source, `into` specifies the destination, and `include` restricts the file set. A `Copy` task preserves contents when no filter/transform is configured. If files need to enter the application classpath, use source set/resource configuration or wire the output to the corresponding packaging task.

### 6.2. Using `expand` to Substitute Placeholders

Gradle `CopySpec.expand(...)` uses Groovy's template mechanism to substitute `$property` or `${expression}` expressions in text files.

Example in `build.gradle.kts`:

```kotlin
tasks.processResources {
    filteringCharset = "UTF-8"

    filesMatching("application-build.properties") {
        expand(
            "appVersion" to project.version.toString(),
            "appName" to project.name,
            "buildEnvironment" to providers.gradleProperty("buildEnvironment")
                .orElse("development").get()
        )
    }
}
```

Source file `src/main/resources/application-build.properties`:

```properties
app.name=${appName}
app.version=${appVersion}
app.environment=${buildEnvironment}
```

Run:

```bash
./gradlew processResources -PbuildEnvironment=staging
```

Gradle processes the file matching `application-build.properties` and writes output to the main source set's resource directory. `filesMatching` limits which files are processed; other resources are copied normally.

`expand` uses Groovy template syntax. If a file contains `${...}` meant for runtime, the Groovy template engine may treat it as an expression to substitute. If a property name is missing from the binding, processing may fail. Therefore, use `expand` only on files designed for this syntax, or pick a different delimiter to avoid conflicts.

### 6.3. Using `@...@` Tokens with `ReplaceTokens`

If you want tokens with a distinct delimiter, you can use Ant's `ReplaceTokens` filter in Gradle. Kotlin DSL example:

```kotlin
import org.apache.tools.ant.filters.ReplaceTokens

tasks.processResources {
    filteringCharset = "UTF-8"

    filesMatching("application-build.properties") {
        filter<ReplaceTokens>(
            "tokens" to mapOf(
                "app.version" to project.version.toString(),
                "app.name" to project.name
            )
        )
    }
}
```

Source file:

```properties
app.name=@app.name@
app.version=@app.version@
database.url=${DATABASE_URL}
```

`ReplaceTokens` uses `@` by default as the opening and closing token delimiter. Thus, `@app.name@` and `@app.version@` are substituted, while `${DATABASE_URL}` is not touched by the Groovy template engine. This fits when files must preserve runtime placeholders of the `${...}` form.

If another delimiter is needed, `beginToken` and `endToken` can be configured in the filter per Ant `ReplaceTokens` API. Make sure everyone on the team knows the chosen token syntax.

### 6.4. Restricting Filtered Files

Do not invoke `expand` or `ReplaceTokens` across the entire resource tree if it contains binaries. Use `filesMatching` or `filesNotMatching` to restrict scope:

```kotlin
tasks.processResources {
    filteringCharset = "UTF-8"

    filesMatching("**/*.properties") {
        expand("appVersion" to project.version.toString())
    }

    filesMatching("**/*.yml") {
        filter<ReplaceTokens>(
            "tokens" to mapOf("app.version" to project.version.toString())
        )
    }
}
```

Images, fonts, JARs, and compressed archives not matching those patterns are copied verbatim. If only a few YAML files have tokens, use more specific patterns instead of filtering all YAML files in the project.

### 6.5. Separating Main Resources and Test Resources

Gradle has `processTestResources` for `src/test/resources`. If test resources require filtering, configure that task separately:

```kotlin
tasks.processTestResources {
    filteringCharset = "UTF-8"
    filesMatching("test-environment.properties") {
        expand(
            "testMode" to providers.gradleProperty("testMode")
                .orElse("local").get()
        )
    }
}
```

Do not place production config files into test resources if tests do not need them. Separating source sets avoids packaging test fixtures or test configuration into the main artifact.

## 7. Comparing Maven Filtering and Gradle Resource Processing

| Aspect | Maven Resources Plugin | Gradle Java Plugin |
|---|---|---|
| Processing task/step | Resources Plugin in lifecycle, usually at `process-resources` | `processResources` and `processTestResources` |
| Default source directories | `src/main/resources`, `src/test/resources` | `src/main/resources`, `src/test/resources` |
| Main output directory | `target/classes` | `build/resources/main` |
| Enabling filtering | `<filtering>true</filtering>` in resource set | `expand`, `filter`, `filesMatching` in CopySpec |
| Property sources | POM, Maven properties, filter files, system/user properties per Maven rules | Map passed to `expand`, Gradle properties, project metadata, or providers |
| Common tokens | `${...}`, `@...@` depending on delimiter configuration | `${...}`/`$name` with Groovy template `expand`; `@...@` with `ReplaceTokens` |
| File restrictions | `includes`/`excludes` on resource set | `filesMatching`, `filesNotMatching`, include/exclude |
| Encoding | `project.build.sourceEncoding` and plugin configuration | `filteringCharset` |
| Test resources | Configurable separately in `<testResources>` | `processTestResources` |

Both tools can copy and filter, though syntax, property sources, and placeholder handling differ. When migrating projects between Maven and Gradle, inspect actual outputs and remaining placeholders in resources.

## 8. Filtering and Encoding

Filtering typically reads file content as text and writes it back out. If the input encoding does not match the encoding used by the build tool, Vietnamese or Unicode characters can become garbled.

UTF-8 file example:

```properties
app.description=Quản lý hàng tồn kho
message.welcome=Chào mừng bạn đến với hệ thống
```

Standardize on UTF-8 across editors, source control, build tools, and runtime. Maven can use `project.build.sourceEncoding`; Gradle Copy tasks have `filteringCharset` when filters are applied. For properties files read directly by Java, pay attention to how properties-reading APIs and the Java version behave; do not assume all legacy APIs handle UTF-8 the same way editors save files.

If a file has a special encoding or is binary, do not enable filtering by default. Copy it verbatim or use a dedicated conversion tool aware of the format.

## 9. Filtering Binary Files Can Corrupt Data

Binary files are not text strings. Their contents can contain bytes matching delimiter characters, null bytes, or sequences that coincidentally resemble tokens. When a filter decodes and re-encodes using a charset, bytes can be altered.

Files to exclude from filtering:

- `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.ico`;
- `.woff`, `.woff2`, `.ttf`, `.otf`;
- `.pdf`;
- `.jar`, `.zip`, `.gz`;
- database files, keystores, or other binary formats.

The Maven Resources Plugin has mechanisms for unfiltered extensions, yet projects should still explicitly define resource sets and excludes to avoid relying on default lists. Gradle should restrict filters using specific text file patterns.

If file corruption is suspected, compare checksums or sizes of resources before and after copying. For files meant to be copied verbatim, apply no text filter.

## 10. Runtime Placeholders and Syntax Conflicts

One of the most common errors is the build tool replacing a placeholder that the framework expects to process at runtime.

Spring Boot example:

```yaml
server:
  port: ${SERVER_PORT:8080}
spring:
  datasource:
    url: ${DATABASE_URL}
    username: ${DATABASE_USERNAME}
    password: ${DATABASE_PASSWORD}
app:
  version: @project.version@
```

In the file above, `${SERVER_PORT:8080}` and `${DATABASE_URL}` are runtime placeholders. `@project.version@` is a build-time token if Maven is configured with the `@` delimiter.

If `${...}` filtering is enabled across the whole file, Maven or Gradle may mistakenly process runtime placeholders. Results can include build warnings, empty values, template errors, or an output file missing the tokens Spring needs to resolve.

Ways to avoid conflicts:

1. Use a distinct delimiter for the build, such as `@...@`.
2. Filter only the necessary files or lines.
3. Configure escaping for placeholders that must remain intact, if supported by the tool and tested.
4. Keep runtime configuration outside the artifact, such as environment variables, mounted configs, or secret stores.

Do not rely on unresolved placeholders being left untouched across every tool. Behavior depends on the filter engine and version. Verify build outputs with an example containing both build tokens and runtime tokens.

## 11. Environment-Specific Values: Build-Time or Runtime?

An application typically has different configurations across local, development, staging, and production. There are two main strategies.

### 11.1. Substituting Values at Build Time

The build produces a separate artifact per environment. For example, `application.properties` is filtered to contain staging or production URLs.

Advantages:

- the artifact contains concrete config values;
- easy to see which configuration was chosen by inspecting output files;
- suitable for non-sensitive values fixed per environment.

Disadvantages:

- requires rebuilding for each environment;
- the same source version can produce different artifacts;
- hard to guarantee the tested artifact is identical to the deployed artifact if each environment rebuilds;
- risk of accidentally embedding secrets into the JAR/WAR.

### 11.2. Substituting Values at Runtime

The artifact is built once, while the environment supplies configuration via environment variables, mounted files, or a configuration service.

Advantages:

- the exact same artifact can be promoted through development, staging, and production;
- no rebuild needed simply to change URLs or connection details;
- secrets can be managed outside the artifact.

Disadvantages:

- the deployment environment must supply all required variables or config files;
- configuration must be validated at startup with clear error messages;
- reproducing an environment requires managing runtime config alongside the artifact.

For service URLs, feature flags, and secrets, runtime configuration is generally preferable if supported by the application. Build-time filtering is better suited for immutable metadata such as version, build name, or non-sensitive release provenance.

## 12. Do Not Embed Secrets in Filtered Resources

A serious mistake is putting a database password or API token into a filter file and letting the build tool substitute it into `application.properties` before packaging.

When that happens, the secret can end up stored in:

- the JAR/WAR;
- the artifact repository;
- the build cache;
- logs or reports;
- copies of the artifact shared across multiple people.

Even with private repositories, artifacts may be downloaded by more pipelines or users than anticipated. Do not treat leaving a filter file uncommitted as sufficient protection for secrets.

Use the secret store of CI or the deployment platform, pass secrets to runtime via managed mechanisms, and do not print values to outputs/logs. If an artifact containing secrets has already been published, treat it as an exposure incident: revoke/rotate the secret and handle the artifact according to organizational policy.

## 13. Filtering and Build Reproducibility

Resource filtering can make artifacts differ even with identical source code. For example, build A substitutes `app.environment=staging`, while build B substitutes `app.environment=production`. This is not necessarily wrong, yet it must be clearly documented.

Factors that change output include:

- selected properties or profiles;
- filter file changes;
- project version;
- environment variables read during the build;
- build timestamps or build numbers;
- encoding or filter plugin versions;
- source file order or file set.

For reproducible builds:

- explicitly declare properties and profiles used;
- avoid pulling implicit values from developer machines;
- avoid writing current timestamps into outputs unless needed;
- pin plugin and build tool versions;
- use consistent encoding;
- filter only necessary files;
- record key build parameters alongside artifact/provenance.

If a single commit must produce one artifact promoted across multiple environments, prefer runtime configuration substitution over per-environment build-time filtering.

## 14. Inspecting Resources After Building

Do not rely solely on logs reporting task success. Read output files to verify that build-time tokens were replaced accurately and runtime tokens remain intact.

With Maven:

```text
target/classes/application-build.properties
target/classes/application.yml
```

With Gradle:

```text
build/resources/main/application-build.properties
build/resources/main/application.yml
```

Check:

- whether output files exist;
- whether relative paths are preserved accurately;
- whether build-time values were substituted properly;
- whether runtime placeholders remain intact;
- whether Vietnamese and Unicode characters suffered encoding corruption;
- whether binary files were copied verbatim;
- whether test resources accidentally entered main outputs.

You can search for leftover tokens using text search commands, while distinguishing tokens intentionally kept for runtime from missed build-time tokens. Do not blindly replace every `${...}` string.

### 14.1. Inspecting JAR/WAR Contents

After packaging, verify which resources actually entered the artifact:

```bash
jar --list --file target/application.jar
```

With Gradle, JARs typically reside under `build/libs`. You can extract a specific file to inspect contents or open the archive with an appropriate tool. For WARs, inspect `WEB-INF/classes` and `WEB-INF/lib` to verify resources and dependencies were packaged properly.

### 14.2. Comparing Source and Output

Having tokens in source files is normal. Outputs should contain substituted values for build-time tokens. Keep both states clear:

```text
Source: app.version=@app.version@
Output: app.version=2.3.0
```

If the output still shows `@app.version@`, the filter did not run, the pattern did not match, or the property was not supplied. If the output became an empty string, check the property source and behavior for missing token values.

## 15. Common Errors and How to Fix Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Token remains unreplaced in output | Filtering not enabled, file pattern did not match, or property not loaded | Check resource set, `filesMatching`, profiles, and filter files |
| Token replaced with empty value | Property exists but is empty, or filter engine resolves missing values per config | Check property source and add explicit validation/defaults |
| Spring reports missing placeholder after build | Build filter mistakenly processed runtime `${...}` | Use a separate delimiter for the build and keep runtime placeholders |
| Images or fonts are corrupted | Binary file passed through text filtering | Exclude extensions from filtering; copy verbatim |
| Vietnamese characters are garbled | Input/output encoding mismatch | Set UTF-8 consistently and verify source file encoding |
| Local build differs from CI | Different properties, profiles, environment, or filter files | Explicitly document build parameters and compare CI config |
| Tests accidentally use production config | Test resources mixed with main resources or shared filters | Configure `testResources`/`processTestResources` separately |
| Artifact contains passwords/tokens | Secrets filtered into resources before packaging | Exclude secrets from build-time filtering; use runtime secret stores |
| Source files modified after build | Task or script edits sources directly instead of writing outputs | Write only to `build/` or `target/` directories |
| Build output does not update after changing a property | Task does not track the property or build cache/inputs are misconfigured | Declare inputs/properties explicitly and inspect task execution |

### 15.1. Maven Diagnostics

Inspect the effective POM:

```bash
./mvnw help:effective-pom
```

View detailed logs for the resources step:

```bash
./mvnw process-resources -X
```

Inspect selected properties/profiles:

```bash
./mvnw help:active-profiles
```

Then open files in `target/classes` to view actual contents. If filtering does not work, check `maven-resources-plugin`, resource directories, `filtering`, `includes`/`excludes`, delimiters, and property sources.

### 15.2. Gradle Diagnostics

Run the resource processing task with logging:

```bash
./gradlew processResources --info
```

Check whether the task was up-to-date, whether file patterns matched, and whether properties have values. Then read outputs in `build/resources/main`.

To force actions to re-run for diagnostics:

```bash
./gradlew processResources --rerun-tasks
```

Do not use `--rerun-tasks` as a permanent fix if a property is not declared as an input or the task fails to detect changes. Fix the configuration and input tracking instead.

## 16. Good Configuration Habits

- Keep source resources in `src/main/resources` or `src/test/resources` according to their purpose.
- Never directly modify source resources during the build.
- Place outputs in `target/` or `build/` so they can be cleaned and recreated.
- Filter only selected text files; exclude binary files from filters.
- Choose a separate delimiter for build-time tokens if files contain runtime placeholders.
- Set encoding explicitly, preferring UTF-8.
- Put properties affecting outputs in managed, reproducible configuration.
- Never embed secrets into resources or artifacts.
- Separate test and production configurations when purposes differ.
- Inspect post-filtering outputs and packaged artifact contents.
- Avoid using implicit environment values from developer machines.
- Record important build parameters so it is clear which configuration produced an artifact.

## 17. End-to-End Practical Workflow

For a file `application-build.properties`, follow this sequence:

1. Create the source file in `src/main/resources` with a build-specific token, e.g., `@app.version@`.
2. Determine the substitution value sourced from the project version, a Gradle property, or a Maven property.
3. Configure filtering only for that file or an appropriate group of text files.
4. Set UTF-8 encoding.
5. Keep runtime placeholders such as `${DATABASE_URL}` intact using a separate delimiter.
6. Run `process-resources` or the corresponding Maven phase.
7. Read the file in `build/resources/main` or `target/classes` to verify the value.
8. Verify images, fonts, and binary files were still copied verbatim.
9. Run tests and package to confirm resources exist on the classpath and in the artifact.
10. Inspect the final artifact and confirm there are no secrets or unreplaced build-time placeholders.

This workflow distinguishes copy errors, filtering errors, classpath errors, and packaging errors. If the resource is correct in output yet missing from the JAR, the issue lies in packaging or source sets; if the output itself is wrong, revisit filter configuration and property sources.

## 18. Practice Exercises

### Exercise 1 — Copy Resources Verbatim

Create `src/main/resources/config/sample.properties` and a small PNG image. Run Maven `process-resources` or Gradle `processResources`. Confirm both files are copied into the output and the directory structure is preserved.

### Exercise 2 — Substitute Version in a Resource

Create `build-info.properties` with a version token. Configure Maven Resources Plugin or Gradle `processResources` to substitute the project version. Build two different versions and compare outputs.

### Exercise 3 — Select Environment

Create an `app.environment` property for development and staging. Select the value using a Maven profile or Gradle property. Inspect outputs for each build.

### Exercise 4 — Preserve Runtime Placeholders

Create a YAML file containing both a build-time token and `${DATABASE_URL}`. Use a separate delimiter for the build to replace the version while preserving the runtime placeholder. Open the output file to verify both behaviors.

### Exercise 5 — Exclude Binaries from Filtering

Place images, fonts, and text files in the same resource directory. Configure filtering to apply only to `.properties` and `.yml`. Compare checksums or sizes of binary files before and after copying.

### Exercise 6 — Verify Test Resources

Create a file in `src/test/resources` and configure a test-only value. Run tests and verify the file appears in `target/test-classes` or `build/resources/test` without appearing in main resource outputs.

### Exercise 7 — Check for Secrets

Create an example configuration with a URL and a non-sensitive mock value. Identify which values can be filtered into the artifact and which must be passed at runtime. Do not use real secrets in exercises.

## 19. Self-Check Questions

1. In which directories do Java resources typically reside?
2. Into which output directories do Maven and Gradle copy main resources?
3. How does copying resources differ from filtering?
4. How does a build-time placeholder differ from a runtime placeholder?
5. Why should you not filter the entire resource tree?
6. Where does Maven enable filtering in resource configuration?
7. What role do Maven filter files play, and from which sources are properties obtained?
8. How do Gradle `processResources`, `filesMatching`, and `expand` work together?
9. How does `ReplaceTokens` prevent conflicts with `${...}`?
10. Why must encoding be set explicitly when filtering files containing Vietnamese characters?
11. What can happen if images or JAR files are filtered?
12. Why should passwords/tokens never be embedded into packaged resources?
13. When should configuration be substituted at build time versus at runtime?
14. How do you verify that resources were filtered properly in the output?
15. Why inspect both resource outputs and the final artifact?

When you understand copying, filtering, and value substitution, you can organize resources into the right source sets, put needed metadata into outputs, keep binary data intact, and avoid interfering with runtime placeholders. This is a critical part of the Java compilation and packaging workflow because resources are also inputs to applications, tests, and release artifacts.
