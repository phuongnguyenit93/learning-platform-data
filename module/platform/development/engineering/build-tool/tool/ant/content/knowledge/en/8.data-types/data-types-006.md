# `FilterSet`, `FilterChain`, and Configuration Data for Content Processing

In a Java project, many resource files must be moved from the source directory to the build directory: `.properties` files, XML, HTML, CSS, JavaScript, configuration templates, or deployment artifacts. Some files contain values that vary by environment, such as application name, service URL, version, or deployment directory. Instead of editing each source file directly for each environment, Apache Ant can process content while copying.

Ant provides two commonly used mechanisms for this work: `FilterSet` and `FilterChain`. `FilterSet` replaces tokens using key/value pairs. `FilterChain` passes content through a chain of text filters that can replace tokens, expand properties, or transform individual lines. Choosing the right mechanism allows configuration data to be injected into output resources in a repeatable and controllable manner.

## 1. Why filter content during a build?

Suppose a project has a configuration template file:

```properties
application.name=@app.name@
application.version=@app.version@
service.url=@service.url@
```

The values inside `@...@` are tokens waiting to be replaced. When building for the test environment, the project may need the test server URL; when building for production, the URL must change. If you edit source files directly for every build, it is easy to accidentally ship one environment's configuration to another or lose the original template content.

A better approach is to keep the template file in the source directory, store configuration data in a separate file, and have Ant produce the processed copy in the output directory:

```text
project/
├── build.xml
├── config/
│   ├── test.properties
│   └── production.properties
├── src/
│   └── main/resources/
│       └── application.properties
└── build/
    └── resources/
        └── application.properties
```

The file in `src` remains the source template; the file in `build` is the generated output for that specific build.

## 2. `FilterSet`: replacing tokens by key/value pairs

`FilterSet` is a group of token filters. Each filter specifies a token and a replacement value. When a filterset-supporting task copies content, Ant searches for tokens in the text and replaces them with the corresponding values.

Simple example:

```xml
<copy file="src/main/resources/application.properties"
      tofile="build/resources/application.properties">
    <filterset begintoken="@" endtoken="@">
        <filter token="app.name" value="Inventory Service"/>
        <filter token="app.version" value="1.4.0"/>
        <filter token="service.url" value="https://test.example.internal"/>
    </filterset>
</copy>
```

Given the source file:

```properties
application.name=@app.name@
application.version=@app.version@
service.url=@service.url@
```

the output content will correspond to the values declared in the filterset:

```properties
application.name=Inventory Service
application.version=1.4.0
service.url=https://test.example.internal
```

Key components:

- `begintoken` specifies the token start delimiter; for example `@`.
- `endtoken` specifies the token end delimiter; for example `@`.
- `<filter token="..." value="..."/>` declares the token name and replacement value.
- `<copy>` performs the copy and applies the filterset during content processing.

Tokens in the source file must match the token name and delimiter pair exactly. With `begintoken="@"` and `endtoken="@"`, the token `@app.name@` maps to the filter with `token="app.name"`.

## 3. Storing token data in a separate configuration file

When there are many tokens or multiple environments, placing values directly in `build.xml` makes the buildfile long and hard to manage. You can store key/value pairs in a properties file:

`config/test.properties`:

```properties
app.name=Inventory Service
app.version=1.4.0
service.url=https://test.example.internal
```

`config/production.properties`:

```properties
app.name=Inventory Service
app.version=1.4.0
service.url=https://api.example.com
```

Then use the `filtersfile` attribute of filterset to read the data:

```xml
<project name="inventory-service" default="copy-test-resources" basedir=".">

    <property name="config.file" location="config/test.properties"/>
    <property name="source.resources" location="src/main/resources"/>
    <property name="output.resources" location="build/resources"/>

    <target name="copy-test-resources">
        <mkdir dir="${output.resources}"/>
        <copy todir="${output.resources}">
            <fileset dir="${source.resources}"/>
            <filterset filtersfile="${config.file}"
                       begintoken="@" endtoken="@"/>
        </copy>
    </target>

</project>
```

The `filtersfile` uses the properties format: each line represents a token name and value pair. For example, `app.name=Inventory Service` supplies the value for the `@app.name@` token in the source content.

When switching environments, you can change the `config.file` property to read the corresponding configuration file. You can also pass the configuration path from the command line using an Ant property, for example:

```sh
ant -Dconfig.file=config/production.properties copy-test-resources
```

For the command above to take effect, the buildfile must reference `${config.file}` in `filtersfile` and declare the default value in a way that allows command-line properties to take precedence. Ant properties are immutable; if `config.file` is set earlier via `<property>`, values passed with `-D` still have higher priority than properties in the buildfile. You can set a default with `<property name="config.file" location="config/test.properties"/>` and override it when invoking Ant.

## 4. `FilterChain`: processing content through multiple filters

`FilterChain` is a sequence of filter readers. Instead of only mapping tokens to values like filterset, it allows combining multiple text-processing steps. For example, you can expand Ant properties in content, replace tokens, filter lines, or transform text before writing to the destination.

An example using `expandproperties` and `replacetokens`:

```xml
<project name="filter-chain-demo" default="copy-resources" basedir=".">

    <property name="app.name" value="Inventory Service"/>
    <property name="app.version" value="1.4.0"/>

    <target name="copy-resources">
        <mkdir dir="build/resources"/>
        <copy todir="build/resources">
            <fileset dir="src/main/resources"/>
            <filterchain>
                <expandproperties/>
                <replacetokens begintoken="@" endtoken="@">
                    <token key="APP_NAME" value="${app.name}"/>
                    <token key="APP_VERSION" value="${app.version}"/>
                </replacetokens>
            </filterchain>
        </copy>
    </target>

</project>
```

The template file can contain both Ant properties and custom tokens:

```properties
application.name=@APP_NAME@
application.version=@APP_VERSION@
build.label=${app.name}-${app.version}
```

`<expandproperties/>` expands `${...}` expressions based on existing Ant properties. `<replacetokens>` replaces tokens by `key` and `value`. Because filters in the chain are applied in declared order, arrange them so the output of the preceding step matches the expected input of the next step.

In this example, the final result is text with properties expanded and tokens replaced. Filter readers can be combined to process content in a pipeline, rather than creating multiple intermediate files for each step.

## 5. Common filter readers in `FilterChain`

Ant provides many built-in filter readers. Depending on your needs, you can choose one or combine several filters inside `<filterchain>`.

| Filter | Purpose |
|---|---|
| `expandproperties` | Expands Ant property expressions of the form `${property.name}` in content |
| `replacetokens` | Replaces tokens by key/value pairs and delimiters |
| `linecontains` | Keeps only lines containing a specified string |
| `linecontainsregexp` | Filters lines based on a regular expression |
| `headfilter` | Keeps a specified number of leading lines of content |
| `tailfilter` | Keeps a specified number of trailing lines of content |
| `prefixlines` | Adds a prefix to each line |
| `tabstospaces` | Converts tab characters to spaces |
| `striplinebreaks` | Removes line-break characters |
| `striplinecomments` | Removes comments according to configured comment rules |
| `replaceregexp` | Replaces text matching a regular expression |

Example filtering lines containing the word `enabled`:

```xml
<copy file="src/config/features.txt" tofile="build/features.txt">
    <filterchain>
        <linecontains>
            <contains value="enabled"/>
        </linecontains>
    </filterchain>
</copy>
```

If the source file is:

```text
feature.login=enabled
feature.payment=disabled
feature.search=enabled
```

the output keeps only lines containing the string `enabled`:

```text
feature.login=enabled
feature.search=enabled
```

Filter readers alter the text stream, so carefully inspect the output when using them to process strictly formatted configuration files.

## 6. Comparing `FilterSet` and `FilterChain`

Both mechanisms can participate in content processing in supporting tasks, yet they address different needs.

| Criterion | `FilterSet` | `FilterChain` |
|---|---|---|
| Primary goal | Replace tokens by token/value pairs | Process text through a sequence of filter readers |
| Declaration syntax | `<filterset>` with `<filter>` or `filtersfile` | `<filterchain>` with nested filter readers |
| Input data | Content containing delimited tokens | Text stream requiring transformation/filtering |
| Capabilities | Token replacement with configurable delimiters | Property expansion, token replacement, line filtering, and content transformation |
| Typical use case | Populating configuration values into template files | Combining multiple content-processing steps |

Choose `FilterSet` when the requirement is primarily replacing explicit placeholders such as `@service.url@`. Choose `FilterChain` when you need a multi-step text-processing pipeline, such as expanding properties then replacing tokens or filtering lines.

Do not use filters simply because a task allows them. If a file needs to be copied verbatim, copy it without enabling content processing. Unnecessary filtering can unintentionally alter data.

## 7. Combining configuration data with multiple environments

A buildfile can accept a profile from the command line and select the corresponding configuration file. Example:

```xml
<project name="environment-build" default="copy-resources" basedir=".">

    <property name="profile" value="test"/>
    <property name="config.file" location="config/${profile}.properties"/>

    <target name="copy-resources">
        <mkdir dir="build/${profile}/resources"/>
        <copy todir="build/${profile}/resources">
            <fileset dir="src/main/resources"/>
            <filterset filtersfile="${config.file}"
                       begintoken="@" endtoken="@"/>
        </copy>
    </target>

</project>
```

The default build uses the `test` profile:

```sh
ant copy-resources
```

To use the `production` profile:

```sh
ant -Dprofile=production copy-resources
```

Because Ant properties are immutable, properties passed from the command line via `-D` are set before properties declared in the buildfile. Thus, the default value `test` is used only when the caller does not pass `profile`.

The configuration file must exist at the path constructed from the profile. If a profile is chosen without a corresponding file, Ant may fail when the filterset reads `filtersfile`. Define clearly how missing configuration files should be handled; do not silently build with another environment's configuration.

## 8. Encoding and limitations when filtering files

FilterSet and FilterChain process text content. They are suitable for configuration files, XML, HTML, CSS, JavaScript, or other text templates. Do not use them to filter binary files such as images, fonts, JARs, ZIPs, or encrypted data, as character conversion can corrupt the contents.

When processing text with diacritics or non-ASCII characters, source and destination file encodings must be specified appropriately. With supporting Ant versions and tasks, you can configure `encoding` and `outputencoding` on the copy task to explicitly specify the read and write charsets. Example:

```xml
<copy todir="build/resources" encoding="UTF-8" outputencoding="UTF-8">
    <fileset dir="src/main/resources" includes="**/*.properties"/>
    <filterset begintoken="@" endtoken="@">
        <filter token="app.name" value="Dịch vụ quản lý"/>
    </filterset>
</copy>
```

Check whether your Ant version and specific task support these encoding attributes. If source and destination use different charsets, an inaccurate declaration can cause character corruption or garbled text.

Additional notes:

- Apply filters only to the file group requiring substitution, such as `**/*.properties` or `**/*.xml`.
- Do not enable filtering on an entire directory if it contains images, fonts, or binary files.
- Tokens in templates should use distinctive delimiters to avoid accidentally replacing ordinary text.
- Configuration values containing special characters must be checked against the target format. String-replacement filters do not automatically escape values into safe XML, JSON, URL, or JavaScript syntax.
- If a token has no corresponding value, check the output to avoid leftover placeholders.

## 9. Common errors and how to handle them

| Symptom | Common cause | Resolution |
|---|---|---|
| Token still remains in output file | Token name or delimiters do not match, or filterset/filterchain was not applied to the task | Compare tokens in the template file with `token`, `begintoken`, and `endtoken`; verify the filter is nested in the right task |
| Configuration file not found | Wrong `filtersfile` path or profile produces a nonexistent filename | Print `${config.file}`, check the file and configuration directory |
| Value does not change despite declared filter | A property or token was referenced with the wrong syntax | Distinguish `@token@`, `${property}`, and `@{macroAttribute}`; use the syntax matching the mechanism |
| Output has corrupted Vietnamese characters | Read/write charset does not match source or destination file | Identify file encoding and configure encodings supported by the task |
| Image or ZIP file corrupted after copy | Text filter was applied to binary data | Exclude binary files from the filtered fileset; copy them verbatim |
| Data modified unexpectedly | FilterChain has multiple steps or filter applied to too many files | Narrow the fileset, check filter order, and compare output against the template |
| Token left behind when config key is missing | Filter file does not define the corresponding token | Add required keys and validate configuration before packaging |

## 10. Sample workflow for configuration resources

A manageable workflow typically consists of these steps:

1. Store template files with tokens in `src/main/resources`.
2. Store token/value pairs in per-environment properties files.
3. Select the profile via a default property or `-D` parameter.
4. Create the output directory with `<mkdir>`.
5. Use `<copy>` combined with `FilterSet` or `FilterChain` to process content.
6. Inspect the resulting files in the build directory before packaging.

Example of verifying output with the `echo` and `copy` tasks:

```xml
<project name="resource-processing" default="prepare-resources" basedir=".">

    <property name="profile" value="test"/>
    <property name="config.file" location="config/${profile}.properties"/>
    <property name="output.dir" location="build/${profile}/resources"/>

    <target name="prepare-resources">
        <mkdir dir="${output.dir}"/>
        <copy todir="${output.dir}" encoding="UTF-8" outputencoding="UTF-8">
            <fileset dir="src/main/resources" includes="**/*.properties"/>
            <filterset filtersfile="${config.file}"
                       begintoken="@" endtoken="@"/>
        </copy>
        <echo message="Processed resources for profile ${profile}: ${output.dir}"/>
    </target>

</project>
```

Run for the test environment:

```sh
ant prepare-resources
```

Run for the production environment:

```sh
ant -Dprofile=production prepare-resources
```

After each run, inspect the contents in `build/test/resources` or `build/production/resources`. Source files are left unchanged by this processing step.

## 11. Checklist for using `FilterSet` and `FilterChain`

- [ ] Determined whether the content needs token substitution or multi-step text transformation.
- [ ] Tokens in templates match the declared delimiters and token names.
- [ ] Configuration data is stored separately and selected accurately by profile.
- [ ] `filtersfile` points to an existing file containing the required key/value pairs.
- [ ] FilterChain is ordered according to the desired processing sequence.
- [ ] Filtering is applied only to text files that need processing.
- [ ] Source and destination encodings are specified appropriately when supported by the task.
- [ ] Output has been checked for leftover tokens, encoding errors, or unexpected data changes.
- [ ] Template files in the source directory remain unchanged after the build.

`FilterSet` is suitable for populating tokens from configuration data; `FilterChain` is suitable for a text-processing pipeline consisting of multiple filter readers. By organizing configuration data separately per environment and filtering only the files that need it, Ant can produce consistent output resources without manually editing source templates.
