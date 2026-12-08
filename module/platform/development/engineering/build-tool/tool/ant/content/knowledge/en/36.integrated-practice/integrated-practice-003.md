# Generating Environment Configuration with Properties, File Templates, and Filters in Apache Ant

An application often needs different configuration values when running on a developer machine, in a testing environment, and in production: API URLs, logging levels, connection timeouts, service names, or feature flags. If each environment has a manually edited configuration copy, it is easy to miss a value, accidentally ship development settings to production, or expose secrets in the repository.

In **Build Tool Ant → Practice**, we will generate configuration using a consistent workflow:

1. Store a **template file** in version control, marking placeholders with tokens such as `@API_URL@`.
2. Define **properties** representing the environment name and configuration values.
3. Use **`<filterset>` and `<copy>`** to substitute tokens with values at build time.
4. Generate the complete configuration file in an Ant-managed output directory.
5. Validate input values, property precedence rules, and automated CI execution.

The result is a repeatable command:

```bash
ant -Dconfig.env=staging generate-config
```

This command creates the staging configuration from the same template used for all other environments, without manually opening configuration files to find and replace URLs.

## 1. Distinguishing Properties, Templates, and Filters

Three concepts have distinct responsibilities:

| Component | Role | Example |
| --- | --- | --- |
| **Ant property** | Holds a value for tasks in `build.xml` to use | `app.api.url=https://api.staging.example.test` |
| **Template** | Describes the shape of the output file, with slots to fill | `api.base-url=@API_URL@` |
| **Filter / filterset** | Specifies which token is replaced by which value during file copying | `<filter token="API_URL" value="${app.api.url}"/>` |
| **Generated configuration** | The complete file consumed by the application or packaging step | `build/generated-config/staging/app.properties` |

Ant does not automatically turn every property into a replaceable token across all files. You must **explicitly specify filters** for the tokens to replace and tell the copy task when to apply them.

```mermaid
flowchart TD
    A["build.properties and -D parameters"] --> C["Ant properties"]
    B["CI environment variables"] --> C
    P["profiles/dev, staging, prod"] --> C
    T["config/app.properties.template<br/>contains @TOKEN@"] --> F["copy + filterset"]
    C --> F
    F --> O["build/generated-config/<environment>/app.properties"]
    O --> R["Application or packaging step"]
```

To keep responsibilities unambiguous, treat templates and profiles as **reviewable, version-controlled inputs**, and rendered files as **regenerated outputs** that can be deleted by `clean`.

## 2. A Small Example Before Building the Complete Project

Suppose we have `config/message.txt.template`:

```text
Application: @APP_NAME@
Environment: @ENV@
```

Create `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="simple-filter-demo" default="generate" basedir=".">
    <property name="app.name" value="Sample Service"/>
    <property name="config.env" value="dev"/>

    <target name="generate">
        <mkdir dir="build/generated"/>
        <copy file="config/message.txt.template"
              tofile="build/generated/message.txt"
              encoding="UTF-8"
              outputencoding="UTF-8"
              overwrite="true">
            <filterset>
                <filter token="APP_NAME" value="${app.name}"/>
                <filter token="ENV" value="${config.env}"/>
            </filterset>
        </copy>
    </target>
</project>
```

Run:

```bash
ant generate
```

`build/generated/message.txt` becomes:

```text
Application: Sample Service
Environment: dev
```

Run with a different environment:

```bash
ant -Dconfig.env=test generate
```

Then the second line becomes `Environment: test`. Values passed via `-D` are set before defaults declared in the Ant file, so the default `dev` does not overwrite them.

In this example, **`<filterset>` is nested inside `<copy>`**. It applies to the file being copied. There is no need to set `filtering="true"` just to make a nested `<filterset>` work; the `filtering` attribute primarily controls whether **global filters** declared with `<filter>` are applied. Using an inline filterset lets readers see the exact rules applied to the generated file.

## 3. Designing the Practice Project: Three Profiles, One Template

We will create a demonstration application named `config-demo` with these environments:

- **dev:** mock API service on a developer machine, verbose logging, short timeout.
- **staging:** testing system endpoint, sufficient logging for observation.
- **prod:** production endpoint, logging and timeout suited for operations.

The URLs below use the `.test` example domain, not real services. This exercise **contains no passwords, API tokens, or private keys**.

### Directory Structure

```text
config-demo/
├── build.xml
├── build.properties
├── config/
│   ├── app.properties.template
│   └── profiles/
│       ├── dev.properties
│       ├── staging.properties
│       └── prod.properties
└── build/
    └── generated-config/          # Created by Ant, do not commit
```

Purpose:

- `build.xml` holds validation, profile loading, and template rendering logic.
- `build.properties` holds shared, non-sensitive settings.
- `config/profiles/*.properties` holds approved defaults for each environment.
- `config/app.properties.template` is the single config layout expected by the application.
- `build/generated-config/` holds output files; `build/` should be added to `.gitignore`.

Key policy: profile files are not copies of the final configuration file. They only list **values**, while ordering, key names, and comments of the output file are maintained in **a single template**.

## 4. Writing the Configuration Template

**File `config/app.properties.template`:**

```properties
# Generated by Ant. Do not edit this file after rendering.
app.name=config-demo
app.environment=@ENV@
api.base-url=@API_URL@
logging.level=@LOG_LEVEL@
http.connect-timeout-ms=@CONNECT_TIMEOUT_MS@
```

This is a text file formatted as application properties. Tokens are delimited by `@`:

| Token in Template | Ant Property Providing Value |
| --- | --- |
| `@ENV@` | `config.env` |
| `@API_URL@` | `app.api.url` |
| `@LOG_LEVEL@` | `app.log.level` |
| `@CONNECT_TIMEOUT_MS@` | `app.timeout.ms` |

Token names **do not have to match** property names. Uppercase short tokens are easy to spot in templates; properties use domain-scoped names for clear traceability in Ant.

For instance, `api.base-url=@API_URL@` becomes `api.base-url=https://api.staging.example.test` when the staging profile is chosen. Lines without tokens are copied verbatim.

### Why Choose Dedicated Tokens Like `@API_URL@`?

An application file may already contain `${name}` syntax, Java expressions, JSON placeholders, or other strings. Using the same delimiters as existing syntax risks accidental substitution during rendering. `<filterset>` allows configuring `begintoken` and `endtoken`; the default syntax is `@TOKEN@`. Choose a token convention that rarely appears as normal data inside templates.

## 5. Declaring Shared and Environment-Specific Properties

**File `build.properties`:**

```properties
# Default when running on a dev machine without passing -D.
config.env=dev
```

**File `config/profiles/dev.properties`:**

```properties
app.api.url=http://localhost:8080
app.log.level=DEBUG
app.timeout.ms=1500
```

**File `config/profiles/staging.properties`:**

```properties
app.api.url=https://api.staging.example.test
app.log.level=INFO
app.timeout.ms=3000
```

**File `config/profiles/prod.properties`:**

```properties
app.api.url=https://api.example.test
app.log.level=WARN
app.timeout.ms=5000
```

All three profiles use **the exact same property names**. They only differ in values. Naming according to a shared contract ensures the rendering task does not need conditional logic such as "if prod use key A, if staging use key B."

All illustrative values are **non-secret configuration**. For real configurations, never put production passwords or tokens directly into committed profile files just to render them during the build.

## 6. Complete `build.xml`: Selecting Profile, Validating, and Rendering

The following example uses built-in Ant tasks and conditions suitable for modern Ant. The workflow has three groups: **environment selection**, **property loading/validation**, and **configuration file generation**.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="config-demo" default="generate-config" basedir=".">

    <!-- 1. Import environment of the process running Ant. -->
    <property environment="env"/>

    <!-- 2. -D takes precedence. If -D is absent, use env APP_ENV. -->
    <condition property="config.env" value="${env.APP_ENV}">
        <isset property="env.APP_ENV"/>
    </condition>

    <!-- 3. Allow CI to override API URL via env or -D. -->
    <condition property="app.api.url" value="${env.APP_API_URL}">
        <isset property="env.APP_API_URL"/>
    </condition>

    <!-- 4. Shared settings and default value. -->
    <property file="build.properties"/>
    <property name="config.env" value="dev"/>

    <!-- 5. All paths are anchored to the project basedir. -->
    <property name="config.dir" location="config"/>
    <property name="profile.file"
              location="${config.dir}/profiles/${config.env}.properties"/>
    <property name="template.file"
              location="${config.dir}/app.properties.template"/>
    <property name="build.dir" location="build"/>
    <property name="generated.dir"
              location="${build.dir}/generated-config/${config.env}"/>
    <property name="generated.file"
              location="${generated.dir}/app.properties"/>

    <!-- 6. Restrict environment names to avoid arbitrary file selection. -->
    <target name="validate-selection">
        <condition property="config.env.allowed">
            <or>
                <equals arg1="${config.env}" arg2="dev"/>
                <equals arg1="${config.env}" arg2="staging"/>
                <equals arg1="${config.env}" arg2="prod"/>
            </or>
        </condition>
        <fail unless="config.env.allowed"
              message="config.env must be dev, staging or prod"/>

        <available file="${profile.file}"
                   property="profile.file.exists"/>
        <fail unless="profile.file.exists"
              message="Profile not found: ${profile.file}"/>

        <available file="${template.file}"
                   property="template.file.exists"/>
        <fail unless="template.file.exists"
              message="Template not found: ${template.file}"/>
    </target>

    <!-- 7. Only load profile after name and files are verified. -->
    <target name="load-profile" depends="validate-selection">
        <property file="${profile.file}"/>
    </target>

    <!-- 8. Validate values before generating the file. -->
    <target name="validate-values" depends="load-profile">
        <condition property="app.api.url.nonblank">
            <and>
                <isset property="app.api.url"/>
                <not>
                    <equals arg1="${app.api.url}"
                            arg2="" trim="true"/>
                </not>
            </and>
        </condition>
        <fail unless="app.api.url.nonblank"
              message="app.api.url is required and must not be blank"/>

        <condition property="app.log.level.allowed">
            <or>
                <equals arg1="${app.log.level}" arg2="DEBUG"/>
                <equals arg1="${app.log.level}" arg2="INFO"/>
                <equals arg1="${app.log.level}" arg2="WARN"/>
                <equals arg1="${app.log.level}" arg2="ERROR"/>
            </or>
        </condition>
        <fail unless="app.log.level.allowed"
              message="app.log.level must be DEBUG, INFO, WARN or ERROR"/>

        <condition property="app.timeout.valid">
            <and>
                <isset property="app.timeout.ms"/>
                <matches string="${app.timeout.ms}"
                         pattern="^[1-9][0-9]*$"/>
            </and>
        </condition>
        <fail unless="app.timeout.valid"
              message="app.timeout.ms must be a positive integer"/>
    </target>

    <!-- 9. Filter tokens from template, write to build directory. -->
    <target name="generate-config" depends="validate-values">
        <mkdir dir="${generated.dir}"/>
        <copy file="${template.file}"
              tofile="${generated.file}"
              encoding="UTF-8"
              outputencoding="UTF-8"
              overwrite="true">
            <filterset begintoken="@" endtoken="@">
                <filter token="ENV" value="${config.env}"/>
                <filter token="API_URL" value="${app.api.url}"/>
                <filter token="LOG_LEVEL" value="${app.log.level}"/>
                <filter token="CONNECT_TIMEOUT_MS"
                        value="${app.timeout.ms}"/>
            </filterset>
        </copy>
        <echo message="Generated configuration: ${generated.file}"/>
    </target>

    <!-- Only delete build-created outputs, not profiles/templates. -->
    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
```

### Why Organize Targets This Way?

**`validate-selection`** permits only three predefined profile names. If CI accidentally passes `config.env=production` while only `prod.properties` exists, the build fails instead of falling back to another file or silently ignoring it.

**`load-profile`** depends on `validate-selection`, ensuring the profile file is checked before Ant reads it. The `<property file="..."/>` task may merely log an informational message rather than reliably failing when a file is missing; therefore, we use `<available>` + `<fail>` for required inputs.

**`validate-values`** runs after `load-profile`, once `app.api.url`, `app.log.level`, and `app.timeout.ms` have been selected. The `<condition>` task validates actual values before generating output.

**`generate-config`** runs only after all checks pass. `overwrite="true"` ensures the file is re-rendered when property values change, even if the template's timestamp is older than the previously generated file. Otherwise, `<copy>`'s up-to-date check could retain stale configuration when only properties changed.

**Local `<filterset>`** makes the token → property mapping explicit right at the file-generating task. Maintainers only need to look in one place to see where `@API_URL@` comes from.

**`generated.dir` includes the environment name** to keep dev, staging, and prod outputs in separate directories. This prevents switching profiles and overwriting another environment's file within the same workspace. If two jobs for the same profile run concurrently on a shared workspace, each job should still be given its own workspace or output directory.

## 7. Running and Observing Output

Assume you are in `config-demo` and the files have been created as shown above.

### 7.1. Dev Environment: Using the Default

```bash
ant clean generate-config
```

Because `build.properties` declares `config.env=dev`, Ant loads `config/profiles/dev.properties` and generates:

```text
build/generated-config/dev/app.properties
```

Contents:

```properties
# Generated by Ant. Do not edit this file after rendering.
app.name=config-demo
app.environment=dev
api.base-url=http://localhost:8080
logging.level=DEBUG
http.connect-timeout-ms=1500
```

### 7.2. Staging Environment: Passing `-D`

```bash
ant -Dconfig.env=staging generate-config
```

Ant selects `config/profiles/staging.properties` and generates:

```text
build/generated-config/staging/app.properties
```

Contents:

```properties
# Generated by Ant. Do not edit this file after rendering.
app.name=config-demo
app.environment=staging
api.base-url=https://api.staging.example.test
logging.level=INFO
http.connect-timeout-ms=3000
```

### 7.3. Prod Environment: Passing the Environment Name

```bash
ant -Dconfig.env=prod generate-config
```

Ant selects `config/profiles/prod.properties` and generates `build/generated-config/prod/app.properties`, where `api.base-url` uses `https://api.example.test`, `logging.level=WARN`, and `http.connect-timeout-ms=5000`.

### 7.4. Overriding a Single Value

If staging for a specific run must call a different API endpoint:

```bash
ant -Dconfig.env=staging \
    -Dapp.api.url=https://api.preview.example.test \
    generate-config
```

`-Dapp.api.url=...` takes higher precedence than the `app.api.url=...` line in the staging profile. `app.log.level` and `app.timeout.ms` are still loaded from the staging file.

This example demonstrates **intentional configuration overrides**, without requiring edits to the profile file for a one-off CI run.

## 8. Using CI Environment Variables Instead of `-D`

In the complete `build.xml`, we imported the environment and mapped two variables:

```xml
<property environment="env"/>

<condition property="config.env" value="${env.APP_ENV}">
    <isset property="env.APP_ENV"/>
</condition>

<condition property="app.api.url" value="${env.APP_API_URL}">
    <isset property="env.APP_API_URL"/>
</condition>
```

On Bash:

```bash
APP_ENV=staging APP_API_URL=https://api.preview.example.test \
    ant -noinput generate-config
```

On PowerShell:

```powershell
$env:APP_ENV = "staging"
$env:APP_API_URL = "https://api.preview.example.test"
ant -noinput generate-config
```

On Windows Command Prompt:

```bat
set "APP_ENV=staging"
set "APP_API_URL=https://api.preview.example.test"
ant -noinput generate-config
```

Environment variables are inherited by the Ant process at startup. Ant only sees them as `env.APP_ENV` and `env.APP_API_URL` properties after calling `<property environment="env"/>`. The `<condition>` tasks then map them into the canonical names `config.env` and `app.api.url`.

Because standard Ant properties **can only be set once**, `-Dconfig.env=prod` still takes precedence over `APP_ENV=staging` if both are present. Avoid reading both `${config.env}` and `${env.APP_ENV}` directly across different targets; using a single canonical name keeps precedence rules easy to follow.

### Precedence Order in This Example

| Priority | Source | Timing / Condition |
| ---: | --- | --- |
| 1 | `-Dconfig.env=...` or `-Dapp.api.url=...` | Values supplied on the command line before processing the buildfile |
| 2 | Same-named property in `-propertyfile` | Loaded at Ant startup, lower priority than `-D` of the same name |
| 3 | OS `APP_ENV` / `APP_API_URL` | `<condition>` sets the canonical name if not already set |
| 4 | `build.properties` | Shared declarations; here sets default `config.env=dev` |
| 5 | `profiles/<env>.properties` | Sets profile values if target properties are not yet set |
| 6 | Default `config.env=dev` in XML | Takes effect only if all earlier sources are absent |

This table applies to **the properties mapped as shown in this example**. Ant does not have a single universal precedence algorithm for arbitrary names; **evaluation order of declarations** determines which property gets set first.

When multiple files declare the same property, moving the file-loading position inside `build.xml` can change the outcome. Thus, clearly define which kind of values each file is responsible for supplying.

## 9. Remember That `-D`, Ant Properties, and Environment Variables Are Three Different Layers

When a user runs:

```bash
ant -Dconfig.env=staging generate-config
```

`config.env` is an **Ant property**. It does not automatically create an `APP_ENV` environment variable for the JVM or other processes.

When a user runs:

```bash
APP_ENV=staging ant generate-config
```

`APP_ENV` is an **OS environment variable**. Ant loads it as `env.APP_ENV`; the `<condition>` block in the build maps it to `config.env`.

If an external script requires its own environment variable, pass it via the child process mechanism, for example:

```xml
<exec executable="some-tool" failonerror="true">
    <env key="APP_ENV" value="${config.env}"/>
    <arg value="--dry-run"/>
</exec>
```

This only illustrates how to pass environment variables to a child process; it is not a complete runnable command if `some-tool` is not installed. In real builds, such a tool also needs explicit versioning, executable path, and permissions.

## 10. Using `<filtersfile>` When There Are Many Tokens

As the number of tokens grows, writing a `<filter token="..." value="..."/>` element for each variable can become verbose. Ant supports reading token definitions from a file inside `<filterset>`.

Suppose CI or a preparation step created `build/filter-values.properties`:

```properties
ENV=staging
API_URL=https://api.staging.example.test
LOG_LEVEL=INFO
CONNECT_TIMEOUT_MS=3000
```

You can apply it as:

```xml
<copy file="config/app.properties.template"
      tofile="build/generated-config/staging/app.properties"
      overwrite="true"
      encoding="UTF-8"
      outputencoding="UTF-8">
    <filterset>
        <filtersfile file="build/filter-values.properties"/>
    </filterset>
</copy>
```

`<filtersfile>` supplies `TOKEN=value` pairs to the filterset. When using this approach, the responsibility for **generating `filter-values.properties`** must be clearly defined: it must exist before copying, have the right encoding, contain no leaked secrets, and be regenerated whenever properties change.

In this lesson's complete example, filters are written directly in `build.xml` to keep mappings explicit. For larger projects, you may generate a controlled filters file from trusted data and use `<filtersfile>`, but avoid adding an extra configuration layer if it makes value origins harder to trace.

### Global Filters vs. Nested Filtersets

Ant also has a `<filter token="..." value="..."/>` task that declares shared global filters. `<copy filtering="true">` applies those global filters. However, global filters have broad scope and can be hard to track when used across many targets.

Compare:

```xml
<!-- Global filter: used by copy when filtering=true. -->
<filter token="ENV" value="${config.env}"/>
<copy file="config/message.txt.template"
      tofile="build/generated/message.txt"
      filtering="true"/>
```

with:

```xml
<!-- Local filterset: rules are visible right at copy. -->
<copy file="config/message.txt.template"
      tofile="build/generated/message.txt">
    <filterset>
        <filter token="ENV" value="${config.env}"/>
    </filterset>
</copy>
```

In the second example, `filtering="true"` is not needed for the nested `<filterset>` to take effect. In builds with multiple configuration files, local filtersets are generally easier to maintain because they avoid accidentally substituting tokens in unrelated copy tasks.

## 11. Applying the Same Filter to Multiple Text Templates

If an application has `service.properties.template`, `logging.properties.template`, and `client.properties.template`, you can process them as a group using `<fileset>` instead of writing three identical `<copy>` tasks.

Structure:

```text
config/templates/
├── service.properties.template
├── logging.properties.template
└── client.properties.template
```

Ant pattern:

```xml
<target name="render-many" depends="validate-values">
    <mkdir dir="${generated.dir}"/>
    <copy todir="${generated.dir}"
          overwrite="true"
          encoding="UTF-8"
          outputencoding="UTF-8">
        <fileset dir="config/templates"
                 includes="**/*.template"/>
        <globmapper from="*.template" to="*"/>
        <filterset begintoken="@" endtoken="@">
            <filter token="ENV" value="${config.env}"/>
            <filter token="API_URL" value="${app.api.url}"/>
            <filter token="LOG_LEVEL" value="${app.log.level}"/>
            <filter token="CONNECT_TIMEOUT_MS"
                    value="${app.timeout.ms}"/>
        </filterset>
    </copy>
</target>
```

Here:

- `<fileset>` selects files ending in `.template` in the templates directory.
- `<globmapper>` strips the `.template` suffix when creating target filenames.
- `<filterset>` substitutes tokens in each text file.
- `overwrite="true"` ensures subsequent renders pick up updated property values.

If templates require different filtering rules, split them into separate copy groups. Never apply text filters to images, fonts, JARs, binary certificates, or non-text files; doing so can corrupt their bytes.

Any new file added to `config/templates/` will automatically be picked up if it matches the pattern. That is convenient when a group of templates shares the same policy; for mandatory files that must be strictly controlled, use explicit includes or check file existence before copying.

## 12. Boundaries Between Templates and Generated Config Files

A maintainable project defines who owns each file:

| File | Who Changes It? | Should It Be Committed? |
| --- | --- | --- |
| `config/app.properties.template` | Developers when changing config structure | Yes |
| `config/profiles/dev.properties` | Developers, under review | Yes, if no secrets are included |
| `config/profiles/prod.properties` | Team responsible for production configuration | Possible, if containing only public/non-sensitive values |
| `build.properties` | Developers or project configuration | Yes |
| `build/generated-config/prod/app.properties` | Generated by Ant at runtime | Usually no |
| Files or variables holding real deployment tokens/credentials | Secret manager / CI runtime | Do not commit |

Do not hand-edit `build/generated-config/staging/app.properties` to fix a bad value: the next Ant run may overwrite that edit. Changes must go into the **profile**, **template**, or **supplied parameters**.

If you need to generate two different configuration variants in the same build run, use two separate output directories or two Ant invocations with explicit inputs. Never let parallel branches modify a shared generated file.

## 13. Validating Data and Detecting Unreplaced Tokens

A filterset only replaces **declared tokens that match exact syntax**. If a template has `@APU_URL@` (a typo) while the filterset only knows `API_URL`, the misspelled token may remain unchanged in the output file while the copy task still completes.

Thus, there are two levels of verification:

1. **Source property validation:** does the value exist, is it non-blank, and does it match the expected data type and environment?
2. **Generated file validation:** were all required tokens replaced, are configuration keys still intact, and do values fit the target environment?

For small files and a fixed token set, `<loadfile>` can read the output and `<contains>` can detect leftover tokens:

```xml
<target name="verify-generated" depends="generate-config">
    <loadfile property="generated.config.text"
              srcFile="${generated.file}"
              encoding="UTF-8"/>

    <condition property="generated.has-unreplaced-tokens">
        <or>
            <contains string="${generated.config.text}"
                      substring="@ENV@"/>
            <contains string="${generated.config.text}"
                      substring="@API_URL@"/>
            <contains string="${generated.config.text}"
                      substring="@LOG_LEVEL@"/>
            <contains string="${generated.config.text}"
                      substring="@CONNECT_TIMEOUT_MS@"/>
        </or>
    </condition>

    <fail if="generated.has-unreplaced-tokens"
          message="Configuration file still contains unreplaced tokens"/>
</target>
```

This snippet is added as an **optional target** to the sample project. Run `ant verify-generated` to render and check known tokens. It does not catch typos in new tokens (such as `@APU_URL@`) because that token is not listed. With many templates, establish a shared token convention and add a check scanning generated outputs for **any remaining `@UPPERCASE_TOKEN@` pattern**.

If a configuration file could contain secrets, do not load its entire content into a property and print it via debug logs or `<echoproperties>`. This example deals only with non-sensitive data.

### Checking for Blank String Inputs

`<isset property="app.api.url"/>` only confirms that the property exists, **not that it has content**. An environment variable provided by CI can still exist with an empty value. Therefore, the main example uses:

```xml
<condition property="app.api.url.nonblank">
    <and>
        <isset property="app.api.url"/>
        <not>
            <equals arg1="${app.api.url}" arg2="" trim="true"/>
        </not>
    </and>
</condition>
```

Real URL values may also need protocol, host, or endpoint allowlist checks. Checking non-blank is a minimum guard against generating missing values, not full URL validation.

## 14. Important Notes on Filters, Delimiters, and Data Formatting

### 14.1. Do Not Filter Binary Files

`<copy>` with a filterset treats contents as text. Applying the same filter task to PNG, JAR, PDF, or other binary files can alter or corrupt their data. Separate them:

```xml
<!-- Text file: apply filterset. -->
<copy file="config/app.properties.template"
      tofile="build/config/app.properties"
      encoding="UTF-8" outputencoding="UTF-8"
      overwrite="true">
    <filterset>
        <filter token="ENV" value="${config.env}"/>
    </filterset>
</copy>

<!-- Binary file: byte-for-byte copy, no filterset. -->
<copy file="src/assets/logo.png"
      tofile="build/assets/logo.png"/>
```

Target directories in this snippet must be created by `<mkdir>` in a preparation step or created as supported by the task. As a project grows, enforce a clear text/binary separation rule to avoid accidentally adding binaries to a filtered fileset.

### 14.2. Encoding Must Be Considered for Both Input and Output

The example sets `encoding="UTF-8"` and `outputencoding="UTF-8"` when copying text templates. This avoids relying on the host machine's default encoding when content includes Vietnamese or Unicode characters.

However, `.properties` files read by Java/Ant mechanisms may follow version- or loader-specific escaping and encoding rules. For non-ASCII values or backslashes, control the formatting and test on the exact chosen Ant/JDK version. In this exercise, profile values are ASCII to focus on property/filter mechanics.

### 14.3. Literal `@` Characters in Data

If a template contains email addresses, a single `@` character does not automatically act as a token. Filtersets only match paired delimiters, such as `@ENV@`. Still, a string that happens to match a token name could be replaced. Therefore, name tokens with a distinct convention, such as `@CFG_API_URL@`, if application content frequently includes `@...@` strings.

### 14.4. Do Not Use Text Substitution to Arbitrarily Edit Structured Formats

Filtersets work well for text templates with predefined slots. They do not parse JSON/YAML/XML structure like a format-aware parser. If you need to conditionally add or remove XML nodes, JSON objects, or YAML blocks, choose a config-generation mechanism that understands the structure and validates against a schema.

For example, inserting `https://api.example.test/path?x=1&y=2` into an XML attribute requires XML escaping; a filterset does not automatically turn `&` into a valid entity. Likewise, quotes and newlines in JSON require JSON escaping. Do not treat simple token replacement as a general-purpose data serializer.

### 14.5. Property Value Changes While Template Timestamp Does Not

`<copy>` typically checks timestamps/sources to decide whether to copy again. In the example, `overwrite="true"` is used because **property values can change even when the template's timestamp does not**. If you omit this attribute, another invalidation mechanism is needed to guarantee generated files reflect new values.

For large projects, you can optimize to regenerate only when inputs change, provided you account for profiles, environment variables, templates, and filter tool versions. Incremental optimizations must never cause a build to use stale configuration.

## 15. Placing Secrets in the Right Stage of the Application Lifecycle

An important boundary separates **publicly shareable build configuration** from **runtime or deployment secrets**.

Values like `app.log.level=INFO`, environment names, or public endpoints can usually live in committed profiles. By contrast:

- Database connection passwords.
- Access tokens for external services.
- Private keys or signing passphrases.
- Credentials used for uploading artifacts.

must not appear in committed templates/profiles or be embedded into public artifacts.

A safer organization lets templates generate only public configuration, while the application reads secrets from the environment or a secret manager **at runtime**. For example, the generated file can specify that the application reads the `DB_PASSWORD` environment variable, rather than containing the password itself.

If a system truly must generate a file containing secrets at deployment time, generate that file **inside a controlled deployment environment**, restrict read permissions, avoid printing its contents, exclude it from long-lived artifacts, and clean it up properly. `<filterset>` is merely text substitution; it does not manage permissions or mask sensitive values.

### Common Pitfall

```xml
<property environment="env"/>

<!-- Avoid putting secret tokens into config files that will be published. -->
<filterset>
    <filter token="DB_PASSWORD"
            value="${env.DB_PASSWORD}"/>
</filterset>
```

If that file gets copied into a ZIP/JAR or uploaded to artifact storage, the secret can travel outside its authorized environment. Never rely solely on CI console masking to conclude an artifact is safe.

## 16. Integrating with Non-Interactive CI/CD Pipelines

A pipeline may execute the following steps:

1. Check out the repository.
2. Provision the right JDK/Ant versions and required dependencies.
3. Determine the desired environment, e.g., `APP_ENV=staging`.
4. Run `ant -noinput clean generate-config`.
5. Validate the generated file before packaging or deploying.
6. Advance the artifact to subsequent stages only when the Ant command succeeds.

Example Bash commands on a runner:

```bash
export APP_ENV=staging
export APP_API_URL=https://api.preview.example.test
ant -noinput -f build.xml clean generate-config
```

As a standalone command using only non-sensitive information:

```bash
ant -noinput \
    -Dconfig.env=prod \
    -Dapp.api.url=https://api.example.test \
    generate-config
```

`-noinput` prevents Ant targets from prompting interactively. The targets in this example do not use `<input>`; missing or invalid data is handled by `<fail>`, ensuring CI exits with an error code rather than hanging for input.

If configurations are generated for multiple services, include both service and environment in output paths, such as `build/generated-config/<service>/<env>/...`. This improves traceability and avoids overwrites when parallel pipeline jobs run.

## 17. Extension Exercises

### Exercise A — Adding a `qa` Environment

Add `config/profiles/qa.properties` containing three properties:

```properties
app.api.url=https://api.qa.example.test
app.log.level=DEBUG
app.timeout.ms=2000
```

Then update the `config.env.allowed` condition to allow `qa`. Run:

```bash
ant -Dconfig.env=qa generate-config
```

Expected output is `build/generated-config/qa/app.properties`. If you add the profile file but forget to update the allowed environments list, the build must fail at `validate-selection`.

### Exercise B — Adding a Feature Flag

Add a line to the template:

```properties
feature.experimental=@FEATURE_EXPERIMENTAL@
```

Add `app.feature.experimental=true` or `false` in each profile file, and declare the new filter:

```xml
<filter token="FEATURE_EXPERIMENTAL"
        value="${app.feature.experimental}"/>
```

Then add a validation condition checking that the property accepts only `true` or `false`. Do not treat any non-`true` string as false by default, because a typo like `flase` would silently slip through.

### Exercise C — Identifying Property Precedence

Set `APP_ENV=staging` in the environment, then invoke:

```bash
ant -Dconfig.env=prod generate-config
```

Observe which profile is selected and explain why using property precedence rules. Next, run:

```bash
ant -Dconfig.env=staging \
    -Dapp.timeout.ms=7000 \
    generate-config
```

Check whether the rendered timeout comes from `-D` or from the staging file. The goal is to understand that **loading a profile does not override properties already set on the command line**.

### Exercise D — Detecting Missing Tokens in Templates

Intentionally mistype `@API_URL@` in the template as `@APU_URL@`, then render. The file may still be generated, leaving the misspelled token unreplaced. Implement a rule that detects any leftover `@UPPERCASE_TOKEN@` pattern in the output so the pipeline fails early.

### Exercise E — Testing Invalid Environments

Run:

```bash
ant -Dconfig.env=unknown generate-config
```

The build must stop before loading any arbitrary profile file. Also try `-Dapp.timeout.ms=abc` and `-Dapp.api.url=` to observe the validation checks.

## 18. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Output file still contains `@API_URL@` | Misspelled token or missing matching filter | Check `<filter token="API_URL">` mapping and scan for unreplaced tokens |
| Changed `APP_ENV` but always gets dev | Environment not imported, wrong name mapped, or `config.env` already set | Check `<property environment="env"/>` and declaration order |
| `-Dapp.api.url` has no effect | Render task reads a different property or old file was not overwritten | Use canonical names, `overwrite="true"`, and verify output path |
| Missing profile file yet build continues | Only `<property file>` used without validation | Check `<available>` + `<fail>` before loading |
| Output file keeps old values | Copy skipped because template timestamp did not change | Use `overwrite="true"` or track all inputs |
| Prod config accidentally uses staging API | Value from `-D` or environment overrode profile | Trace precedence sources and log **non-secret metadata** |
| Text file has corrupted Vietnamese characters | Inconsistent source/target encoding | Explicitly configure encoding and check properties file rules |
| ZIP or image file corrupted | Filterset applied to binary files | Filter text only; copy binaries byte-for-byte |
| Hand-edited generated config disappears | Output belongs to Ant; next render overwrites it | Edit templates/profiles/inputs rather than generated outputs |
| CI hangs waiting for input | Another script or child tool prompts interactively | Pass `-noinput` to Ant and use batch mode/timeouts for child tools |
| Secret token leaked in ZIP or logs | Secret rendered into artifact or echoed property | Move secrets to runtime/CI, restrict permissions, never print values |
| Two jobs write to the same generated file | Shared workspace and output path | Assign separate workspaces or output directories per job |

## 19. Decision Model for Generating Configuration with Ant

When a new configuration value is required, decide how to handle it by asking:

```mermaid
flowchart TD
    A["Need to add a configuration value"] --> B{"Is it a secret?"}
    B -->|Yes| C["Supply at runtime or deployment environment<br/>do not package secrets"]
    B -->|No| D{"Does it vary by environment?"}
    D -->|No| E["Keep in template or managed default"]
    D -->|Yes| F["Name an Ant property<br/>and set values in profiles"]
    F --> G{"Does CI need to override?"}
    G -->|Yes| H["Allow -D / environment with clear precedence"]
    G -->|No| I["Read selected profile"]
    H --> J["Validate inputs"]
    I --> J
    E --> J
    J --> K["copy + filterset to build directory"]
    K --> L["Verify generated config and package if valid"]
```

For applications with a moderate number of configuration settings, `<property>` + template + `<filterset>` is a simple and readable way to produce per-environment configurations. Its effectiveness comes from **clear boundaries**: properties hold values, templates define layout, filtersets perform substitution, and validation targets ensure valid inputs before generating files. Consequently, switching from dev to staging or prod only changes **declared inputs** rather than manually editing the same configuration file.

## References

- [Apache Ant Manual — Property Task](https://ant.apache.org/manual/Tasks/property.html): properties from files, environment, and immutability rules.
- [Apache Ant Manual — FilterSet Type](https://ant.apache.org/manual/Types/filterset.html): tokens, delimiters, nested filters, and `<filtersfile>`.
- [Apache Ant Manual — Copy Task](https://ant.apache.org/manual/Tasks/copy.html): `<copy>`, `filtering`, nested filtersets, overwrite, and encoding.
- [Apache Ant Manual — Condition Task](https://ant.apache.org/manual/Tasks/condition.html): validating values with `<condition>`.
- [Apache Ant Manual — Available Task](https://ant.apache.org/manual/Tasks/available.html) and [Fail Task](https://ant.apache.org/manual/Tasks/fail.html): checking required inputs and failing builds on invalid configuration.
