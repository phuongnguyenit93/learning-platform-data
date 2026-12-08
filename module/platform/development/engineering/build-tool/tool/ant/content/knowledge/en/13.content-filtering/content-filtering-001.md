# Replacing Tokens with FilterSet and Token Syntax

In a Java project, many configuration files or documents require values that vary by environment and release version. For example, the same `application.properties` template may be used for development, testing, and production environments; the application name, service address, or release version will differ with each packaging run.

Apache Ant provides **FilterSet** to replace marked tokens in source files with configured values. Buildfile authors place tokens in templates, declare token–value mappings in a FilterSet, and then use the FilterSet in a task that supports filtering, such as `copy`. This approach allows a single text template to generate multiple configuration files tailored to each environment.

## 1. What Is a Token?

A token is a piece of text that marks a position where the build needs to substitute another value. With Ant's default FilterSet, tokens are surrounded by `@` characters on both ends.

For example, the template file `application.properties.template`:

```properties
app.name=@APP_NAME@
app.version=@APP_VERSION@
app.environment=@ENVIRONMENT@
service.url=@SERVICE_URL@
```

The strings `@APP_NAME@`, `@APP_VERSION@`, `@ENVIRONMENT@`, and `@SERVICE_URL@` are tokens. They are not Ant property syntax; they are substitution placeholders recognized by FilterSet.

If the FilterSet declares:

| Token | Replacement value |
|---|---|
| `APP_NAME` | `inventory-service` |
| `APP_VERSION` | `2.4.1` |
| `ENVIRONMENT` | `production` |
| `SERVICE_URL` | `https://api.example.test` |

then the output file has the corresponding content:

```properties
app.name=inventory-service
app.version=2.4.1
app.environment=production
service.url=https://api.example.test
```

FilterSet locates the token between the pair of delimiters, looks up the declared value, and replaces the token with that value. Every occurrence of a configured token in the processed content can be replaced.

## 2. Declaring a FilterSet with filter

FilterSet is an Ant data type containing one or more filters. Each filter uses a `<filter>` element with two main attributes:

- `token`: the token name to search for, excluding the leading and trailing delimiters.
- `value`: the text value that replaces the token.

Example:

```xml
<filterset>
    <filter token="APP_NAME" value="inventory-service"/>
    <filter token="APP_VERSION" value="2.4.1"/>
    <filter token="ENVIRONMENT" value="production"/>
</filterset>
```

With the default `@` delimiter, the FilterSet above replaces `@APP_NAME@`, `@APP_VERSION@`, and `@ENVIRONMENT@` in the filtered content.

### 2.1. Combining Ant Properties with Token Values

FilterSet values are commonly taken from properties to avoid hardcoding configuration in multiple places:

```xml
<property name="app.name" value="inventory-service"/>
<property name="app.version" value="2.4.1"/>
<property name="environment" value="development"/>

<filterset>
    <filter token="APP_NAME" value="${app.name}"/>
    <filter token="APP_VERSION" value="${app.version}"/>
    <filter token="ENVIRONMENT" value="${environment}"/>
</filterset>
```

Here there are two distinct substitution mechanisms:

1. `${app.name}`, `${app.version}`, and `${environment}` are Ant property references inside the buildfile.
2. `@APP_NAME@`, `@APP_VERSION@`, and `@ENVIRONMENT@` are tokens inside text files processed by FilterSet.

Ant resolves properties to produce the values for the FilterSet configuration; then the task uses FilterSet to replace tokens in source files. These two syntaxes should not be confused with each other.

## 3. Using FilterSet in the copy Task

A common usage is placing FilterSet inside the `<copy>` task. The copy task reads the source file, replaces the configured tokens, and writes the processed content to the destination file.

Suppose there is a template file:

```text
src/main/config/application.properties.template
```

We want to generate the file:

```text
build/config/application.properties
```

The buildfile can be written as:

```xml
<project name="filterset-demo" default="prepare-config" basedir=".">

    <property name="app.name" value="inventory-service"/>
    <property name="app.version" value="2.4.1"/>
    <property name="environment" value="development"/>
    <property name="config.src" location="src/main/config"/>
    <property name="config.dest" location="build/config"/>

    <target name="prepare-config">
        <mkdir dir="${config.dest}"/>

        <copy file="${config.src}/application.properties.template"
              tofile="${config.dest}/application.properties"
              inputencoding="UTF-8"
              outputencoding="UTF-8">
            <filterset>
                <filter token="APP_NAME" value="${app.name}"/>
                <filter token="APP_VERSION" value="${app.version}"/>
                <filter token="ENVIRONMENT" value="${environment}"/>
            </filterset>
        </copy>
    </target>

</project>
```

When running:

```bash
ant prepare-config
```

Ant creates the destination directory, reads the template file, replaces the declared tokens, and writes the processed configuration file. The source file remains the original template; the copy task creates new content at the destination location.

### 3.1. Copying Multiple Files Using the Same FilterSet

If a group of text files shares the same tokens, FilterSet can be combined with FileSet:

```xml
<copy todir="build/config"
      inputencoding="UTF-8"
      outputencoding="UTF-8">
    <fileset dir="src/main/config/templates">
        <include name="**/*.properties.template"/>
        <include name="**/*.xml.template"/>
    </fileset>

    <filterset>
        <filter token="APP_NAME" value="${app.name}"/>
        <filter token="APP_VERSION" value="${app.version}"/>
        <filter token="ENVIRONMENT" value="${environment}"/>
    </filterset>
</copy>
```

The copy task processes the files selected by FileSet and applies FilterSet to their contents. This approach is suitable when multiple configuration templates share the same set of tokens.

If only certain files should be filtered, restrict FileSet to the text files that need token replacement. Do not apply FilterSet broadly to every file in a directory that also contains images, JARs, ZIPs, or binary data.

## 4. Using the Default Token Delimiters

By default, FilterSet uses `@` as both the start and end token character. Therefore:

```text
@APP_NAME@
@BUILD_NUMBER@
@SERVICE_URL@
```

are interpreted as tokens named `APP_NAME`, `BUILD_NUMBER`, and `SERVICE_URL`, respectively.

Token names in FilterSet are declared without `@`:

```xml
<filterset>
    <filter token="APP_NAME" value="inventory-service"/>
</filterset>
```

If the template file contains `@APP_NAME@`, FilterSet replaces that part with `inventory-service`.

Tokens must match the declared names. For example, `@APP_NAME@` and `@APP_NAME_VERSION@` are two different tokens. A token without a mapping in FilterSet is normally kept as-is in the output; this can help detect unprovided configuration, but it can also leave placeholders in release files if not checked.

## 5. Changing the Token Start and End Characters

If `@` may appear frequently in files or does not fit the project's conventions, FilterSet allows changing the delimiters using two attributes:

- `begintoken`: the string that starts a token.
- `endtoken`: the string that ends a token.

Example using `@{` and `}`:

```xml
<filterset begintoken="@{" endtoken="}">
    <filter token="APP_NAME" value="inventory-service"/>
    <filter token="VERSION" value="2.4.1"/>
</filterset>
```

With the configuration above, text templates need to use the syntax:

```text
app.name=@{APP_NAME}
app.version=@{VERSION}
```

FilterSet looks for tokens with the opening delimiter `@{` and closing delimiter `}`. Values in the `token` attribute remain only the token names, excluding the delimiters.

### 5.1. Why Choose Appropriate Delimiters?

A file may contain many strings that look like tokens but carry a different meaning. For example, a document might contain an email address like `dev@example.test`, or annotation or template syntax from another framework. If an overly common delimiter is chosen, FilterSet may replace unintended text segments.

Some guidelines:

- Choose a character pair unlikely to appear naturally in template files.
- Use the same token convention across templates in the same project.
- Do not change the delimiters in the buildfile while forgetting to update the syntax in template files.
- If a template uses multiple placeholder systems, avoid letting FilterSet mistakenly process placeholders belonging to the other system.

## 6. Loading Filters from a Configuration File

When the number of tokens is large or values vary by environment, token–value mappings can be separated into a properties file. FilterSet supports the `filtersfile` attribute to load filters from a file.

Example file `config/production.filters`:

```properties
APP_NAME=inventory-service
APP_VERSION=2.4.1
ENVIRONMENT=production
SERVICE_URL=https://api.example.test
```

Buildfile:

```xml
<copy file="src/application.properties.template"
      tofile="build/application.properties"
      inputencoding="UTF-8"
      outputencoding="UTF-8">
    <filterset filtersfile="config/production.filters"/>
</copy>
```

FilterSet reads key/value pairs from the file. For the key `APP_NAME`, the token in the template file still has the form `@APP_NAME@`; the value after `=` is the replacement content.

### 6.1. Separating Filter Files by Environment

One file per environment can be maintained:

```text
config/
├── development.filters
├── staging.filters
└── production.filters
```

Example `development.filters`:

```properties
ENVIRONMENT=development
SERVICE_URL=http://localhost:8080
```

Example `production.filters`:

```properties
ENVIRONMENT=production
SERVICE_URL=https://api.example.test
```

The buildfile can select the file based on a property:

```xml
<property name="environment" value="development"/>
<property name="filters.file" location="config/${environment}.filters"/>

<target name="prepare-config">
    <copy file="src/application.properties.template"
          tofile="build/application.properties"
          inputencoding="UTF-8"
          outputencoding="UTF-8">
        <filterset filtersfile="${filters.file}"/>
    </copy>
</target>
```

Run with the default:

```bash
ant prepare-config
```

Select staging:

```bash
ant -Denvironment=staging prepare-config
```

Select production:

```bash
ant -Denvironment=production prepare-config
```

The `environment` property determines which filters file is loaded. As a result, the same template file can produce configurations for multiple environments.

### 6.2. Combining filtersfile with Inline filter Declarations

Within a single FilterSet, filters can be loaded from a file while adding build-specific tokens with `<filter>` elements:

```xml
<filterset filtersfile="config/production.filters">
    <filter token="BUILD_NUMBER" value="${build.number}"/>
    <filter token="BUILD_DATE" value="${build.date}"/>
</filterset>
```

The filters file holds stable environment-specific configuration values, while the buildfile supplements per-build information such as the build number or creation date. When the same token is declared in multiple places, avoid confusing duplicate names; establish a single authoritative source for each token.

## 7. Reusing a FilterSet with id and refid

If multiple copy tasks need the same filter set, a FilterSet can be declared once with `id` and then referenced with `refid`:

```xml
<filterset id="release.filters">
    <filter token="APP_NAME" value="${app.name}"/>
    <filter token="APP_VERSION" value="${app.version}"/>
    <filter token="ENVIRONMENT" value="${environment}"/>
</filterset>

<target name="copy-config">
    <copy file="src/config/application.properties.template"
          tofile="build/config/application.properties">
        <filterset refid="release.filters"/>
    </copy>

    <copy file="src/config/banner.txt.template"
          tofile="build/config/banner.txt">
        <filterset refid="release.filters"/>
    </copy>
</target>
```

Both copy tasks use the same token set. If the `APP_VERSION` value needs to change, only the referenced property or the corresponding FilterSet definition needs to be updated.

When using `refid`, the FilterSet element is a reference to an already declared configuration. Do not place additional `<filter>` elements or other configuration attributes inside the referencing element itself.

## 8. How Do FilterSet and Ant Properties Differ?

Both mechanisms can substitute text, but they operate in different places and at different times.

| Criterion | Ant Property | FilterSet |
|---|---|---|
| Common syntax | `${app.name}` | `@APP_NAME@` |
| Processed content | Values in the buildfile and locations supporting property expansion | File content processed by tasks that support filtering |
| Declaration | `<property name="app.name" value="..."/>` | `<filterset><filter token="APP_NAME" value="..."/></filterset>` |
| Purpose | Managing build process configuration | Replacing placeholders in input files |
| Where used | Task attributes, targets, paths, messages, and build configuration | Template files copied or processed by FilterSet-capable tasks |

Example combining both mechanisms:

```xml
<property name="app.version" value="3.2.0"/>

<copy file="src/version.txt.template" tofile="build/version.txt">
    <filterset>
        <filter token="VERSION" value="${app.version}"/>
    </filterset>
</copy>
```

In the buildfile, `${app.version}` is replaced with `3.2.0` to produce the filter value. In the template file, `@VERSION@` is replaced with that value when the copy task applies the FilterSet.

Do not assume FilterSet will automatically replace every `${...}` expression in a template file. To use FilterSet token syntax, write tokens using the delimiters configured for FilterSet.

## 9. FilterSet Is Not an Arbitrary Content-Substitution Engine

FilterSet replaces declared tokens. It is not a full template language and does not automatically perform:

- Conditional statements such as “if production, use URL A”.
- Loops to generate multiple lines or multiple XML elements.
- Expression evaluation or function calls inside tokens.
- Searching and replacing strings that merely resemble tokens when names do not match.
- Automatically fetching secret configuration from external systems.

If conditions are needed, use targets, properties, or appropriate tasks to select the filters file. If complex structural processing is needed, use a dedicated templating tool or a separate generation step.

Example of selecting an environment with a property:

```xml
<property name="environment" value="development"/>

<condition property="environment.development">
    <equals arg1="${environment}" arg2="development"/>
</condition>

<target name="prepare-development" if="environment.development">
    <!-- Prepare development configuration. -->
</target>
```

In practice, Ant's target conditions check the existence of the property named in `if` or `unless`; they do not directly compare the string `environment` with `development`. If a filters file needs to be chosen based on a value, construct a path property or use a condition mechanism suited to the Ant version in use.

## 10. Encoding and Types of Files to Filter

FilterSet replaces text, so attention must be paid to encoding when reading source files and writing destination files. If a template is saved in UTF-8, configure the matching encoding on the copy task:

```xml
<copy file="src/config/application.properties.template"
      tofile="build/config/application.properties"
      inputencoding="UTF-8"
      outputencoding="UTF-8">
    <filterset>
        <filter token="APP_NAME" value="inventory-service"/>
    </filterset>
</copy>
```

If encoding is not specified, reading and writing may depend on the default encoding of the runtime environment. This can corrupt Vietnamese diacritics or non-ASCII characters when transferring files between machines.

### 10.1. Do Not Filter Binary Files

Token filtering should not be applied to binary files such as:

- PNG, JPEG, and GIF images.
- JAR, WAR, and ZIP files.
- Fonts, audio, video, or binary data files.
- Compressed files or files encoded in proprietary formats.

FilterSet processes content using a text-based mechanism. If a task reads and writes a binary file as text, the data may be altered or corrupted. When copying an entire directory containing multiple file types, separate the text FileSet to be filtered from the binary FileSet to be copied verbatim.

Example:

```xml
<!-- Text templates with token filtering. -->
<copy todir="build/config"
      inputencoding="UTF-8"
      outputencoding="UTF-8">
    <fileset dir="src/config">
        <include name="**/*.properties.template"/>
        <include name="**/*.xml.template"/>
    </fileset>
    <filterset>
        <filter token="ENVIRONMENT" value="${environment}"/>
    </filterset>
</copy>

<!-- Binary resources copied verbatim. -->
<copy todir="build/assets">
    <fileset dir="src/assets">
        <include name="**/*.png"/>
        <include name="**/*.jpg"/>
        <include name="**/*.woff2"/>
    </fileset>
</copy>
```

## 11. Common Errors When Using FilterSet

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Token remains unchanged in the output file | Token not declared or token name mismatch | Compare exact names between template and `token` |
| No tokens are replaced | FilterSet not placed inside a file-processing task or task does not support FilterSet | Check the task and the nested `<filterset>` placement |
| Unintended text segment replaced | Delimiter is too common or token matches normal content | Choose distinct delimiters and easily identifiable token names |
| Vietnamese characters are garbled | Read or write encoding mismatch | Set `inputencoding` and `outputencoding` to match the file |
| Image or JAR file is corrupted | Text filtering applied to binary data | Separate text files and binary files into distinct copy groups |
| Token not replaced even though property exists | Confusing `${property}` with `@TOKEN@` or custom delimiters | Check token syntax and `begintoken`/`endtoken` |
| Filters file not loaded | Incorrect `filtersfile` path or missing file | Verify the path and missing-filters-file handling configuration |
| Incorrect environment configuration | Build loaded the wrong filters file or environment property has a different value | Print the environment property and filters path to the log |

### 11.1. Checking Unreplaced Tokens

After generating the configuration file, the `loadfile` task can be used to read its contents into a property and print it to the log in development environments:

```xml
<target name="show-generated-config">
    <loadfile property="generated.config"
              srcFile="build/config/application.properties"
              encoding="UTF-8"/>
    <echo message="${generated.config}"/>
</target>
```

Do not print production configuration files containing passwords, access tokens, or sensitive data to CI logs. When only verifying that tokens were replaced, test with a non-secret sample file or use a verification step that prints only safe fields.

### 11.2. Token Mismatch Due to Custom Delimiters

If a FilterSet declares:

```xml
<filterset begintoken="@{" endtoken="}">
    <filter token="APP_NAME" value="inventory-service"/>
</filterset>
```

then the expected token syntax in the source file is `@{APP_NAME}`. If the file still uses `@APP_NAME@`, FilterSet will not find the token under the new delimiters.

Avoid using `${` as the opening delimiter if the template file also contains Ant property placeholders `${...}` or syntax from another template engine. Keeping the default `@...@` delimiters or choosing a distinct low-conflict pair is usually easier to maintain.

## 12. Complete Example: Generating Configuration for Multiple Environments

Suppose a project has the structure:

```text
application/
├── build.xml
├── config/
│   ├── development.filters
│   ├── staging.filters
│   └── production.filters
├── src/
│   └── config/
│       ├── application.properties.template
│       └── logback.xml.template
└── build/
```

Template file `application.properties.template`:

```properties
app.name=@APP_NAME@
app.version=@APP_VERSION@
environment=@ENVIRONMENT@
service.url=@SERVICE_URL@
```

File `config/development.filters`:

```properties
APP_NAME=inventory-service
APP_VERSION=2.4.1-SNAPSHOT
ENVIRONMENT=development
SERVICE_URL=http://localhost:8080
```

File `config/production.filters`:

```properties
APP_NAME=inventory-service
APP_VERSION=2.4.1
ENVIRONMENT=production
SERVICE_URL=https://api.example.test
```

Buildfile:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory-service" default="prepare-config" basedir=".">

    <property name="environment" value="development"/>
    <property name="filters.file" location="config/${environment}.filters"/>
    <property name="template.dir" location="src/config"/>
    <property name="config.dir" location="build/config"/>

    <target name="prepare-config">
        <mkdir dir="${config.dir}"/>

        <copy todir="${config.dir}"
              inputencoding="UTF-8"
              outputencoding="UTF-8">
            <fileset dir="${template.dir}">
                <include name="*.template"/>
            </fileset>
            <filterset filtersfile="${filters.file}"/>
            <mapper type="glob" from="*.template" to="*"/>
        </copy>
    </target>

</project>
```

Run for development:

```bash
ant prepare-config
```

Run for staging:

```bash
ant -Denvironment=staging prepare-config
```

Run for production:

```bash
ant -Denvironment=production prepare-config
```

On each run, Ant selects the corresponding filters file, reads the templates, and generates configuration files in `build/config`. The mapper strips the `.template` suffix, so `application.properties.template` becomes `application.properties` and `logback.xml.template` becomes `logback.xml`. Template files in `src/config` are not modified. If a filters file for an environment does not exist, the task reports an error according to its missing-filters-file handling configuration; therefore, a file must be provided for every supported environment.

In real environments, do not store passwords or secrets directly in filters files managed alongside source code. Retrieve sensitive values from CI secrets or the deployment environment, restrict access permissions, and do not print them to logs.

## 13. Principles for Maintainable FilterSet Usage

- Give tokens clear names, such as `APP_VERSION`, `SERVICE_URL`, and `ENVIRONMENT`.
- Use the same delimiters across the entire template group.
- Declare a FilterSet once and reuse it via `id`/`refid` when multiple tasks need the same configuration.
- Use separate filters files per environment when values vary by environment.
- Combine Ant properties to manage configuration values and filters file paths.
- Filter only text files; copy binary files verbatim.
- Specify encoding explicitly if files contain non-ASCII characters.
- Check for unreplaced tokens before packaging artifacts.
- Avoid letting placeholders from other templating systems be mistakenly processed by FilterSet.
- Do not put passwords, API keys, or secrets into committed filters files or logs.

## 14. Conclusion

FilterSet enables Apache Ant to replace tokens in file content with declared values. Each filter maps a token name to a value; by default, tokens take the form `@TOKEN@`, though delimiters can be changed via `begintoken` and `endtoken`. Filters can be declared inline, loaded from a properties file, or reused via `id` and `refid`.

When FilterSet is combined with the `copy` task, a single template file can produce multiple environment-specific configuration files without modifying source files. Distinguish token syntax from Ant's `${...}` properties, choose suitable delimiters, filter only text files, and control encoding. Clear FilterSet organization makes configuration generation repeatable, easy to change, and consistent across environments.