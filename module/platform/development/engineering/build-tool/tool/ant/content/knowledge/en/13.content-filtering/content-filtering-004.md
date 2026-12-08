# Copying Resources with Filtering and Separating Text Files from Binary Files

In a Java project, the resources directory typically contains many kinds of files: `.properties` configs, XML, HTML, documentation text, images, fonts, and other binary files. When creating a release package, these files usually need to be copied to an output directory. Some text files need placeholders replaced with build values, such as the application version or service URL. Binary files must be copied intact.

Apache Ant provides the `<copy>` task along with content-filtering mechanisms:

- `filterset` replaces tokens in file content, such as `@APP_VERSION@` with `1.2.0`.
- `filterchain` applies a chain of filters to transform content during copying.
- The `filtering="true"` attribute enables global filters declared with the `<filter>` task.

The critical point is clearly identifying which files are text to be filtered and which files are binary to be kept intact. If text filtering is applied to images, JAR files, PDFs, or other binary data, the contents may be altered and the output files may become unusable.

After this lesson, you will be able to:

- Copy resources using the `<copy>` task and FileSet.
- Replace tokens in text files using `filterset`.
- Use global filters via `<filter>` and `filtering="true"`.
- Transform content using `filterchain`.
- Separate text and binary copy steps.
- Organize include/exclude rules to avoid accidentally filtering images, fonts, archives, or executables.

## 1. Copying Resources with the `<copy>` Task

The `<copy>` task copies a single file or a group of resources to a destination location. For a specific file, use the `file` and `tofile` attributes:

```xml
<copy file="src/config/app.properties"
      tofile="build/config/app.properties" />
```

For multiple files, use `fileset` and specify the target directory with `todir`:

```xml
<copy todir="build/resources">
    <fileset dir="src/main/resources">
        <include name="**/*" />
    </fileset>
</copy>
```

FileSet selects files under `src/main/resources`. The copy task preserves the relative directory structure when placing them in `build/resources`.

For example, if the source has the structure:

```text
src/main/resources/
├── app.properties
├── messages/
│   └── vi.txt
└── images/
    └── logo.png
```

then the destination directory has the corresponding structure:

```text
build/resources/
├── app.properties
├── messages/
│   └── vi.txt
└── images/
    └── logo.png
```

### 1.1. Selecting Files with `include` and `exclude`

FileSet lets you select files by name or path patterns. For example, copying only XML and properties files:

```xml
<copy todir="build/config">
    <fileset dir="src/main/resources">
        <include name="**/*.xml" />
        <include name="**/*.properties" />
        <exclude name="**/local/**" />
    </fileset>
</copy>
```

The pattern `**/*.xml` selects XML files at any directory level; `**/*.properties` selects properties files; `exclude` omits files under any `local` directory at any depth.

Patterns are evaluated relative to the FileSet's `dir` directory. When separating text and binary groups, use specific patterns instead of selecting everything with `**/*` and applying text filtering to all of them.

### 1.2. Common Attributes of `copy`

| Attribute | Meaning |
|---|---|
| `file` | Specific source file to copy. |
| `tofile` | Path of the destination file when copying a single source to a single file. |
| `todir` | Destination directory when copying one or more sources. |
| `overwrite` | Forces overwriting destination files even if the destination is newer or already exists. |
| `preservelastmodified` | Preserves the source file's modification timestamp on the destination file. |
| `flatten` | Strips the relative directory structure when copying into the destination directory. |
| `filtering` | Enables global filters declared with the `<filter>` task. |
| `failonerror` | Controls whether the build fails if the copy operation encounters an error. |

Example:

```xml
<copy todir="build/resources"
      overwrite="true"
      preservelastmodified="true">
    <fileset dir="src/main/resources">
        <include name="**/*.properties" />
    </fileset>
</copy>
```

`overwrite="true"` is useful when you want the output refreshed from source on every build. `preservelastmodified="true"` preserves the source timestamp, which can help downstream tools that rely on modification times.

## 2. Filtering Tokens in Text Files with `filterset`

FilterSet replaces tokens in file contents. By default, tokens are surrounded by `@` characters on both sides.

For example, the source file `src/main/resources/app.properties` contains:

```properties
app.name=SampleApp
app.version=@APP_VERSION@
api.baseUrl=@API_BASE_URL@
```

In the buildfile, declare the replacement values:

```xml
<copy todir="build/resources">
    <fileset dir="src/main/resources">
        <include name="app.properties" />
    </fileset>
    <filterset>
        <filter token="APP_VERSION" value="1.2.0" />
        <filter token="API_BASE_URL" value="https://api.example.com" />
    </filterset>
</copy>
```

The output file has the content:

```properties
app.name=SampleApp
app.version=1.2.0
api.baseUrl=https://api.example.com
```

Where:

- `token` is the token name, without the surrounding `@` delimiters.
- `value` is the replacement content.
- `filterset` holds one or more token/value pairs.

FilterSet is nested inside the copy task, so the files processed by that task receive the corresponding substitutions. Therefore, restrict FileSet to text files that genuinely require token replacement.

### 2.1. Changing Token Delimiters

If the text content already uses `@...@` for another purpose, custom delimiters can be chosen with `begintoken` and `endtoken`:

```xml
<copy todir="build/config">
    <fileset dir="src/config">
        <include name="app.properties" />
    </fileset>
    <filterset begintoken="${" endtoken="}">
        <filter token="app.version" value="${app.version}" />
        <filter token="build.name" value="${build.name}" />
    </filterset>
</copy>
```

With this configuration, the source content can use `${app.version}` and `${build.name}` as tokens for Ant to replace. Choose delimiters appropriate for the file format and any placeholders already used by the application.

### 2.2. Loading Tokens from a Configuration File

Not all tokens have to be written directly inside `build.xml`. Token/value pairs can be stored in a filter file:

File `filters/release.properties`:

```properties
APP_VERSION=1.2.0
API_BASE_URL=https://api.example.com
```

Buildfile:

```xml
<copy todir="build/resources">
    <fileset dir="src/main/resources">
        <include name="**/*.properties" />
        <include name="**/*.xml" />
    </fileset>
    <filterset>
        <filtersfile file="filters/release.properties" />
    </filterset>
</copy>
```

`filtersfile` loads token/value pairs from a file. This helps separate configuration by environment, such as `development.properties`, `staging.properties`, and `production.properties`.

Manage filter files as regular configuration data. Do not place passwords, access tokens, or secret keys in publicly committed files or unprotected outputs.

### 2.3. Using Ant Properties as Replacement Values

Replacement values can be drawn from already declared properties:

```xml
<project name="filtered-copy" default="copy-text">
    <property name="app.version" value="2.4.1" />
    <property name="api.base.url" value="https://api.example.com" />

    <target name="copy-text">
        <copy todir="build/resources">
            <fileset dir="src/main/resources">
                <include name="**/*.properties" />
            </fileset>
            <filterset>
                <filter token="APP_VERSION" value="${app.version}" />
                <filter token="API_BASE_URL" value="${api.base.url}" />
            </filterset>
        </copy>
    </target>
</project>
```

Different values can be passed from the command line:

```bash
ant -Dapp.version=2.5.0 -Dapi.base.url=https://staging.example.com copy-text
```

Because standard Ant properties are set only once, values passed via `-D` already exist before the default values in the buildfile are evaluated and are therefore preserved.

## 3. Global Filters: `<filter>` and `filtering="true"`

The `<filter>` task declares a token/value pair in the project's global filter set. The `<copy>` task applies those global filters only when `filtering="true"` is enabled.

Example:

```xml
<project name="global-filter-demo" default="copy-config">
    <property name="app.version" value="1.2.0" />
    <filter token="APP_VERSION" value="${app.version}" />
    <filter token="BUILD_LABEL" value="release" />

    <target name="copy-config">
        <copy todir="build/config" filtering="true">
            <fileset dir="src/config">
                <include name="**/*.properties" />
            </fileset>
        </copy>
    </target>
</project>
```

Source files can contain `@APP_VERSION@` or `@BUILD_LABEL@`. When the copy task runs with `filtering="true"`, Ant applies the global filters and replaces the matching tokens.

Distinguishing the two declaration styles:

| Mechanism | Scope | How Enabled |
|---|---|---|
| `<filter>` | Declares global token/value pairs across the project. | Copy task sets `filtering="true"` to apply global filters. |
| Nested `<filterset>` in `<copy>` | Token/value set bound to a specific copy task. | Declared directly inside the task. |

For environment-specific or file-group-specific configuration, a nested FilterSet usually makes the scope easier to see. Global filters are convenient when multiple copy tasks need the exact same set of tokens.

## 4. Transforming Content with `filterchain`

FilterSet focuses on token replacement. `filterchain` is a sequence of content filters (FilterReaders) applied as a task reads data. It suits text transformations such as token replacement, property expansion, line selection, or whitespace processing.

Example using `replacetokens` inside a filterchain:

```xml
<copy todir="build/config">
    <fileset dir="src/config">
        <include name="app.properties" />
    </fileset>
    <filterchain>
        <replacetokens>
            <token key="APP_VERSION" value="${app.version}" />
            <token key="ENVIRONMENT" value="${environment}" />
        </replacetokens>
    </filterchain>
</copy>
```

With `replacetokens`, tokens are surrounded by `@` by default. For example, `@APP_VERSION@` is replaced by the value of the `app.version` property.

### 4.1. Expanding Properties in Content with `expandproperties`

If source files directly contain `${property.name}` syntax, the `<expandproperties/>` filter can be used:

Source file `src/config/app.properties`:

```properties
app.version=${app.version}
app.environment=${environment}
```

Buildfile:

```xml
<property name="app.version" value="2.4.1" />
<property name="environment" value="staging" />

<target name="copy-config">
    <copy todir="build/config">
        <fileset dir="src/config">
            <include name="**/*.properties" />
        </fileset>
        <filterchain>
            <expandproperties />
        </filterchain>
    </copy>
</target>
```

Result in the destination file:

```properties
app.version=2.4.1
app.environment=staging
```

Use `expandproperties` only for text files intentionally containing Ant property references. If the content needs to keep `${...}` intact for another application to process, do not apply this filter to that file.

### 4.2. Combining Multiple Filters in Order

A filterchain can contain multiple filters. They are declared in processing order, so the output of one filter becomes the input to the next.

Example:

```xml
<copy todir="build/config">
    <fileset dir="src/config">
        <include name="message.txt" />
    </fileset>
    <filterchain>
        <replacetokens>
            <token key="APP_NAME" value="SampleApp" />
        </replacetokens>
        <striplinebreaks />
    </filterchain>
</copy>
```

In the example, Ant replaces tokens first, and then `striplinebreaks` removes line breaks according to the filter's behavior. Thus the second filter receives content whose tokens have already been substituted. Add only the transformation steps truly needed; an overly long filterchain can make understanding the output harder.

## 5. Why Separate Text Files from Binary Files?

Text files represent content as characters under an encoding such as UTF-8. Token filters can read the text, locate strings, and replace them with other values.

Binary files contain bytes in specialized formats. Those bytes may represent image pixels, PDF structures, compressed archives, Java classes, audio, or fonts. They are not plain text.

Examples:

| Category | Common Examples | Should Text Filtering Be Applied? |
|---|---|---|
| Configuration text | `.properties`, `.xml`, `.yml`, `.json` | Yes, if the content has tokens to replace. |
| Frontend text | `.html`, `.css`, `.js`, `.txt` | Yes, if placeholders and replacement scope are well defined. |
| Source code | `.java`, `.kt` | Only for specific needs; normally compile source separately rather than substituting tokens arbitrarily. |
| Images | `.png`, `.jpg`, `.gif`, `.ico` | No. Copy bytes verbatim. |
| Archives and libraries | `.zip`, `.jar`, `.war` | No. Copy bytes verbatim or use dedicated archive tasks. |
| Binary documents | `.pdf`, `.docx`, `.xlsx` | No. |
| Fonts and media | `.woff`, `.ttf`, `.mp3`, `.mp4` | No. |
| Bytecode | `.class` | No. |

The list of extensions is only a guide. A format like SVG is typically text-based XML, whereas some `.dat` files may be binary. Classify based on actual format and usage, not merely on filename.

If a filterset or filterchain is applied to binary files, reading and writing them as text can alter bytes, corrupting the files or making them unreadable by the application. Therefore, splitting copy tasks into two separate groups ensures precise control over which group is filtered.

## 6. Separating Text and Binary Copy Steps

Suppose the resources directory has the structure:

```text
src/main/resources/
├── app.properties
├── messages/
│   └── vi.txt
├── templates/
│   └── index.html
├── images/
│   ├── logo.png
│   └── banner.jpg
├── fonts/
│   └── app.woff2
└── lib/
    └── helper.jar
```

We split it into two targets or two copy tasks:

1. Text group: selects only the extensions that require token replacement and applies filterset.
2. Binary group: selects images, fonts, archives, and other binary files; attaches no filterset or filterchain.

Example:

```xml
<project name="resource-copy" default="copy-resources" basedir=".">
    <property name="resources.dir" location="src/main/resources" />
    <property name="dist.resources.dir" location="build/resources" />
    <property name="app.version" value="1.2.0" />
    <property name="environment" value="production" />

    <target name="copy-text-resources">
        <copy todir="${dist.resources.dir}" overwrite="true">
            <fileset dir="${resources.dir}">
                <include name="**/*.properties" />
                <include name="**/*.xml" />
                <include name="**/*.yml" />
                <include name="**/*.yaml" />
                <include name="**/*.json" />
                <include name="**/*.html" />
                <include name="**/*.txt" />
            </fileset>
            <filterset>
                <filter token="APP_VERSION" value="${app.version}" />
                <filter token="ENVIRONMENT" value="${environment}" />
            </filterset>
        </copy>
    </target>

    <target name="copy-binary-resources">
        <copy todir="${dist.resources.dir}" overwrite="true">
            <fileset dir="${resources.dir}">
                <include name="**/*.png" />
                <include name="**/*.jpg" />
                <include name="**/*.jpeg" />
                <include name="**/*.gif" />
                <include name="**/*.ico" />
                <include name="**/*.woff" />
                <include name="**/*.woff2" />
                <include name="**/*.ttf" />
                <include name="**/*.jar" />
                <include name="**/*.zip" />
                <include name="**/*.pdf" />
            </fileset>
        </copy>
    </target>

    <target name="copy-resources"
            depends="copy-text-resources,copy-binary-resources" />
</project>
```

The `copy-text-resources` target selects only extensions considered text that need token substitution. The `copy-binary-resources` target selects binary types and declares no filters. The `copy-resources` target coordinates both steps.

### 6.1. Why Do Both Copy Tasks Use the Same Destination Directory?

The two FileSets select disjoint files while preserving the same relative directory structure. Hence, they can write into the same `build/resources` directory without overwriting each other's content, provided the selection patterns do not overlap.

If a file could match both groups, adjust the patterns or add explicit exclusions so that the file is processed in only one way. For instance, an `.svg` file should not fall into both a filtered text group and a binary group simply because it is used as an image. SVG is a text-based XML format; filter it only if you genuinely need to replace placeholders inside it.

### 6.2. Filtering by Directory Instead of Extension

If the project already organizes resources into separate directories, you can split them by structure:

```text
resources/
├── filtered-text/
│   ├── app.properties
│   └── index.html
└── binary/
    ├── logo.png
    └── app.woff2
```

Then the FileSets become simpler:

```xml
<copy todir="build/resources">
    <fileset dir="resources/filtered-text" />
    <filterset>
        <filter token="APP_VERSION" value="${app.version}" />
    </filterset>
</copy>

<copy todir="build/resources">
    <fileset dir="resources/binary" />
</copy>
```

Grouping by directory works well when resource groups have stable processing rules. If sources are managed by multiple teams and the directory layout cannot change, grouping by extension with `include`/`exclude` may be more convenient.

## 7. Global Filters or Local FilterSet?

Both mechanisms solve the same token-replacement need, but their usage scopes differ.

### Local FilterSet

```xml
<copy todir="build/config">
    <fileset dir="src/config">
        <include name="app.properties" />
    </fileset>
    <filterset>
        <filter token="APP_VERSION" value="${app.version}" />
    </filterset>
</copy>
```

Tokens are declared right on the copy task that uses them. This lets readers clearly see which group of files receives which filters.

### Global Filters

```xml
<filter token="APP_VERSION" value="${app.version}" />

<copy todir="build/config" filtering="true">
    <fileset dir="src/config">
        <include name="**/*.properties" />
    </fileset>
</copy>
```

Token/value pairs are registered at the project level, and copy tasks enable `filtering="true"` to apply them. This is convenient when multiple copy steps share the same configuration.

| Criterion | Local FilterSet | Global Filters |
|---|---|---|
| Declaration | Inside the copy task. | Using the `<filter>` task in the project. |
| Enabling filtering | Nesting a FilterSet inside the task. | Setting `filtering="true"` on copy. |
| Scope | Specific copy task. | Copy tasks with global filtering enabled. |
| Easier to read when | Each file group has different tokens. | Many tasks share common tokens. |

## 8. Things to Watch Out for When Replacing Tokens

### 8.1. Tokens May Appear Unintentionally

If a token is too generic, such as `@NAME@`, it may appear in documentation, code examples, or user content meant to stay intact. FilterSet could then replace unintended occurrences.

Choose meaningful token names unlikely to collide, such as:

```text
@APP_RELEASE_VERSION@
@PUBLIC_API_BASE_URL@
@BUILD_COMMIT_ID@
```

Apply filtersets only to files that follow an explicit placeholder convention.

### 8.2. Replacement Values May Contain Special Characters

Replacement values are written directly into file content. Ensure values are valid for the destination format. For example, when replacing a token in XML, a value containing `&` or `<` must be escaped according to XML rules; FilterSet does not automatically guarantee the replacement produces valid XML.

Similarly, when replacing tokens in JSON, values containing double quotes, backslashes, or control characters must be escaped per JSON syntax. If generating JSON, use properly encoded values rather than inserting arbitrary raw strings directly.

### 8.3. Do Not Replace Placeholders Belonging to Other Systems

Some formats use their own syntax such as `${ENV_VAR}`, `{{name}}`, `%NAME%`, or `@token@`. If a file needs to preserve placeholders for another application or platform to process at runtime, do not apply a filterchain or filterset that would substitute those placeholders.

For example, if a configuration needs to keep `${DATABASE_URL}` intact for the deployment environment, do not run `expandproperties` on that file unless Ant is explicitly responsible for substituting that value.

### 8.4. Character Encoding and Unicode Content

When filtering text, input and output encodings can affect Vietnamese diacritics and Unicode characters. Standardize source file encoding and check encoding configuration options on the task/filter in your Ant version. Do not assume every file is UTF-8 merely because it has a `.txt` or `.properties` extension.

If source files use a legacy encoding, identify that encoding before converting or filtering. Whenever possible, standardize project text files on UTF-8 to minimize differences across build machines.

## 9. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tokens still appear verbatim in destination files | Token name mismatch, different delimiters, or global filtering not enabled. | Check `token`, `begintoken`, `endtoken`, and `filtering="true"` if using global filters. |
| Tokens replaced in unintended files | FileSet selection is too broad or filters applied to the whole group. | Separate FileSets or copy tasks for the text files that need filtering. |
| Images or JARs fail to open after copying | Filterset/filterchain processed binary data as text. | Copy binary files in a separate task without any attached filters. |
| Resulting XML/JSON is invalid | Replacement value contains characters requiring escaping in the target format. | Encode/escape replacement values according to XML or JSON syntax. |
| Vietnamese characters are garbled | Source encoding and read/write encoding do not match. | Standardize on UTF-8 and configure appropriate encoding attributes. |
| Placeholders belonging to another system were overwritten | Filter expanded placeholder syntax that the application needs to keep. | Do not apply that filter to the file, or choose distinct tokens that do not collide with the application's syntax. |
| Destination file does not update | Copy task skipped destination file because it was newer or overwrite was not configured. | Check timestamps and consider `overwrite="true"` if needed. |
| Files placed in the wrong location | `flatten` used or source pattern behaves unexpectedly. | Check `todir`, FileSet directory structure, and the `flatten` attribute. |

## 10. Complete Example: Environment-Specific Configuration

Suppose an application has two source files:

`src/main/resources/config/app.properties`:

```properties
app.name=SampleApp
app.version=@APP_VERSION@
environment=@ENVIRONMENT@
api.url=@API_BASE_URL@
```

`src/main/resources/config/banner.txt`:

```text
Welcome to @APP_NAME@ version @APP_VERSION@
```

And a binary resources directory:

```text
src/main/resources/
├── config/
│   ├── app.properties
│   └── banner.txt
└── static/
    ├── logo.png
    └── fonts/
        └── app.woff2
```

Buildfile:

```xml
<project name="filtered-resources" default="prepare-resources" basedir=".">
    <property name="resources.dir" location="src/main/resources" />
    <property name="dist.dir" location="build/resources" />

    <property name="app.version" value="1.0.0" />
    <property name="app.name" value="SampleApp" />
    <property name="environment" value="development" />
    <property name="api.base.url" value="https://dev-api.example.com" />

    <target name="copy-text">
        <copy todir="${dist.dir}" overwrite="true">
            <fileset dir="${resources.dir}">
                <include name="**/*.properties" />
                <include name="**/*.txt" />
            </fileset>
            <filterset>
                <filter token="APP_NAME" value="${app.name}" />
                <filter token="APP_VERSION" value="${app.version}" />
                <filter token="ENVIRONMENT" value="${environment}" />
                <filter token="API_BASE_URL" value="${api.base.url}" />
            </filterset>
        </copy>
    </target>

    <target name="copy-binary">
        <copy todir="${dist.dir}" overwrite="true">
            <fileset dir="${resources.dir}">
                <include name="**/*.png" />
                <include name="**/*.jpg" />
                <include name="**/*.jpeg" />
                <include name="**/*.gif" />
                <include name="**/*.woff" />
                <include name="**/*.woff2" />
                <include name="**/*.ttf" />
            </fileset>
        </copy>
    </target>

    <target name="prepare-resources" depends="copy-text,copy-binary">
        <echo message="Resources copied to ${dist.dir}" />
    </target>
</project>
```

Run:

```bash
ant -Dapp.version=2.0.0 -Denvironment=production -Dapi.base.url=https://api.example.com prepare-resources
```

The `app.properties` and `banner.txt` files in the destination directory receive the substituted token values. Images and fonts are copied by a separate task with no filterset, so their bytes remain intact.

Destination directory result:

```text
build/resources/
├── config/
│   ├── app.properties
│   └── banner.txt
└── static/
    ├── logo.png
    └── fonts/
        └── app.woff2
```

## 11. Practice Lab

Create a project:

```text
copy-filter-lab/
├── build.xml
└── src/main/resources/
    ├── config/
    │   └── app.properties
    ├── text/
    │   └── welcome.txt
    └── images/
        └── logo.png
```

Contents of `config/app.properties`:

```properties
app.name=@APP_NAME@
app.version=@APP_VERSION@
```

Contents of `text/welcome.txt`:

```text
Welcome to @APP_NAME@!
Current release: @APP_VERSION@
```

Write a buildfile to:

1. Declare properties `app.name`, `app.version`, and `build.dir`.
2. Copy `.properties` and `.txt` files separately into `${build.dir}/resources`, replacing `APP_NAME` and `APP_VERSION` tokens with FilterSet.
3. Copy `.png` files to the same destination directory using a separate copy task, without filterset or filterchain.
4. Create a `copy-resources` target that depends on the two copy sub-targets.
5. Allow passing a different version from the command line using `-Dapp.version=...`.
6. Inspect the copied text files and compare the source and destination images to confirm the image was not processed as text.

Hint for the text group:

```xml
<copy todir="${build.dir}/resources">
    <fileset dir="src/main/resources">
        <include name="**/*.properties" />
        <include name="**/*.txt" />
    </fileset>
    <filterset>
        <filter token="APP_NAME" value="${app.name}" />
        <filter token="APP_VERSION" value="${app.version}" />
    </filterset>
</copy>
```

Hint for the binary group:

```xml
<copy todir="${build.dir}/resources">
    <fileset dir="src/main/resources">
        <include name="**/*.png" />
    </fileset>
</copy>
```

### Self-Check Questions

1. What rule does `filterset` follow when replacing tokens?
2. What is the difference between a FilterSet nested inside a copy task and global filters declared with `<filter>`?
3. What does `filtering="true"` do?
4. What kinds of transformations is `filterchain` suitable for?
5. Why should text files and binary files be separated into distinct copy tasks?
6. Is an SVG file necessarily binary just because it is used as an image?
7. When replacing tokens in XML or JSON, what should be watched out for regarding replacement values?
8. If an application needs to preserve `${DATABASE_URL}`, why should `expandproperties` not be applied to that file?

### Suggested Answers

- FilterSet replaces tokens enclosed by a pair of delimiters (default `@`) according to `token` and `value` pairs.
- A local FilterSet applies to a specific copy task; `<filter>` declares global filters, used when copy enables `filtering="true"`.
- `filtering="true"` enables applying global filters to the copied content.
- FilterChain uses content filters such as `replacetokens`, `expandproperties`, and other filter readers.
- Separating them ensures only text is processed by filters, keeping binary file bytes intact.
- No. SVG is typically text-based XML; filter it only when token substitution in its content is actually needed.
- Replacement values must be valid in XML or JSON syntax, including escaping special characters.
- `expandproperties` may replace placeholders that the application needs to receive and evaluate at runtime.

## Conclusion

The `<copy>` task can copy a single file or a group of resources selected by FileSet. For text files, FilterSet replaces tokens and FilterChain performs content transformations; global filters are declared with `<filter>` and enabled via `filtering="true"`. Classify resources clearly, separate text copy tasks from binary copy tasks, and apply filters only to the file groups that genuinely need modification. This organization enables flexible environment-specific configuration while preserving images, fonts, archives, PDFs, and other binary files intact.