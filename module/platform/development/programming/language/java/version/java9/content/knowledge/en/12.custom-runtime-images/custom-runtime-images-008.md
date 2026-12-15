# Retaining Required Application Resources and Locale Data in a Custom Runtime

When packaging a Java application into a custom runtime with `jlink`, the goal is not only to reduce JDK size. The runtime must retain enough modules, resources, and locale data so the features the application uses continue to function.

Two groups of data must be distinguished:

- **Application resources:** configuration files, `ResourceBundle`s, templates, schemas, images, or metadata packaged inside the application's modules/JARs.
- **JDK locale data:** data used by `NumberFormat`, `DateFormat`, `Collator`, `Calendar`, and other internationalization APIs. Extended locale data is provided by the `jdk.localedata` module.

`jlink` links the specified modules along with their dependencies. Resources inside linked modules are normally retained unless a plugin configuration excludes resources. Locale data specifically can be restricted with the `--include-locales` plugin. To use this plugin, `jdk.localedata` must be included in the linked module set via `--add-modules`.

## 1. Understanding the Two Types of Data to Retain

| Data Type | Examples | How to Ensure Presence in Runtime |
|---|---|---|
| Application resources | `Messages_fr.properties`, `app.properties`, `template.html` | Package resources into linked modules/JARs; avoid plugins excluding those files |
| JDK locale data | Number/date formatting rules, collation, and locale calendars | Link `jdk.localedata` and select locales with `--include-locales` |
| Module containing code using resources | `com.example.localeapp` | Add the application module to `--add-modules` or as a dependency of a root module |
| Service providers | Providers declared via `uses`/`provides` | Include required providers in the image; consider `--bind-services` |

Do not treat `--include-locales` as an option for packaging the application's own translation files. It filters JDK locale data in `jdk.localedata`. `Messages_fr.properties` files owned by the application must still be built and packaged alongside the application module.

## 2. How Are Application Resources Retained?

Resources are not Java code, yet they may be essential for the application to work. For example:

- `ResourceBundle`s containing localized UI text.
- Properties files containing default configuration.
- HTML or email templates.
- XML/JSON schemas and mapping data.
- Metadata or service configuration files.

If a resource resides inside a module included in the image by `jlink`, that resource is retained by default. However, `javac` only compiles Java source code; it does not automatically copy properties files, templates, or images from the source directory to the output directory. The build process must copy these files into the corresponding location in the module output or package them into the modular JAR.

Example module structure:

~~~text
src/
└── com.example.localeapp/
    ├── module-info.java
    └── com/example/localeapp/
        ├── Main.java
        ├── Messages.properties
        └── Messages_fr.properties
~~~

The two properties files are resources of package `com.example.localeapp`. When building the module, keep them in the matching relative location in the module output:

~~~text
mods/
└── com.example.localeapp/
    ├── module-info.class
    └── com/example/localeapp/
        ├── Main.class
        ├── Messages.properties
        └── Messages_fr.properties
~~~

With Maven, Gradle, or other build tools, check the resource source set configuration and artifact contents after building. In examples using `javac` directly, resources must be copied manually.

### 2.1. ResourceBundle in a Named Module

`ResourceBundle` can look up properties files by base name and locale. For example:

~~~java
ResourceBundle messages =
        ResourceBundle.getBundle(
                "com.example.localeapp.Messages",
                Locale.FRANCE
        );

System.out.println(messages.getString("greeting"));
~~~

With `Locale.FRANCE`, the lookup may use `Messages_fr_FR.properties`, then `Messages_fr.properties`, and the root bundle `Messages.properties` according to `ResourceBundle` fallback rules.

Place bundles inside the module that owns them and test access from the proper module. Named module encapsulation rules still apply; if another module needs to access a resource residing inside a package of a providing module, design appropriate API/resource access and package opening levels.

### 2.2. Do Not Let Plugins Exclude Needed Resources

`jlink` has the `--exclude-resources` plugin to exclude resources by pattern. For example:

~~~bash
jlink --exclude-resources '**.jcov'
~~~

If an overly broad pattern is used, application properties files or resources can be stripped from the runtime. Before enabling a resource-excluding plugin, test the pattern against actual module contents and exercise resource-reading features.

Options like `--compress` only compress resources; `--strip-debug` removes debug info. They do not replace identifying which resources need to be retained. Pay special attention to `--exclude-resources` because this option can drop application data.

## 3. JDK Locale Data and the `jdk.localedata` Module

The JDK includes locale data serving internationalization APIs. Part of the baseline data resides in core modules; extended locale data is provided via the `jdk.localedata` module.

Applications may use APIs such as:

- `NumberFormat` to format numbers and currencies.
- `DateFormat` or `DateTimeFormatter` to display dates and times.
- `Collator` to compare and sort strings according to language rules.
- `Calendar` to handle locale-specific calendars.
- `ResourceBundle` to retrieve application translations; these bundles are application resources, not JDK locale data.

If the application needs extended locales, include `jdk.localedata` in the runtime. `jlink` provides the `--include-locales` plugin to limit which locales are kept, rather than including all extended locale data in the image.

### 3.1. `--include-locales` Syntax

Syntax:

~~~bash
jlink --module-path <module-path> \
      --add-modules <root-modules> \
      --include-locales=<language-tags> \
      --output <runtime-image>
~~~

Example:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.example.localeapp,jdk.localedata \
      --include-locales=en,fr \
      --output runtime
~~~

Where:

- `--module-path` specifies JDK modules and application modules.
- `--add-modules` specifies root modules to include in the image. `jlink` resolves required dependencies.
- `jdk.localedata` must be present in the added module list for the locale data filtering plugin to operate.
- `--include-locales` takes a comma-separated list of BCP 47 language tags.
- `--output` is the generated runtime image directory.

Tags are matched according to RFC 4647 locale matching rules. For example, you can use `en`, `ja`, or patterns like `*-IN` depending on the locales the application must support. Choose tags suited to product requirements and test specific locales in the final runtime.

**If `--include-locales` is used without adding `jdk.localedata`, `jlink` reports an error.** On JDK 24, the observed message is:

~~~text
Error: jdk.localedata module was not specified with --add-modules option
~~~

This is a root module configuration error, not a bug in `ResourceBundle` or application code.

### 3.2. Checking `jlink` Plugins on the Active JDK

The plugin list can change across JDK versions. Check directly:

~~~bash
jlink --list-plugins
~~~

Look for `--include-locales` and resource-related plugins. You can also view general syntax:

~~~bash
jlink --help
~~~

Do not assume a plugin option is available on every JDK just because it appears in another project's script. Runtime builds must be verified on the JDK used to generate the image.

## 4. Complete Example: Retaining a Resource Bundle and French Locale

This example creates an application module with a French resource bundle. The custom runtime keeps only `en` and `fr` locales, yet must still retain the application's `Messages_fr.properties` file.

### 4.1. Source Structure

~~~text
project/
├── src/
│   └── com.example.localeapp/
│       ├── module-info.java
│       └── com/example/localeapp/
│           ├── Main.java
│           ├── Messages.properties
│           └── Messages_fr.properties
└── mods/
~~~

File `src/com.example.localeapp/module-info.java`:

~~~java
module com.example.localeapp {
}
~~~

File `src/com.example.localeapp/com/example/localeapp/Main.java`:

~~~java
package com.example.localeapp;

import java.text.NumberFormat;
import java.util.Arrays;
import java.util.Locale;
import java.util.ResourceBundle;

public class Main {
    public static void main(String[] args) {
        Locale locale = Locale.FRANCE;

        ResourceBundle messages = ResourceBundle.getBundle(
                "com.example.localeapp.Messages",
                locale
        );

        NumberFormat number =
                NumberFormat.getNumberInstance(locale);

        System.out.println(messages.getString("greeting"));
        System.out.println(number.format(12345.67));
        System.out.println(
                "fr_FR available: " +
                Arrays.asList(Locale.getAvailableLocales()).contains(locale)
        );
    }
}
~~~

File `src/com.example.localeapp/com/example/localeapp/Messages.properties`:

~~~properties
greeting=Hello
~~~

File `src/com.example.localeapp/com/example/localeapp/Messages_fr.properties`:

~~~properties
greeting=Bonjour
~~~

`ResourceBundle` selects the French bundle if the corresponding resource is present. `NumberFormat` uses the French locale to format numbers using JDK locale data.

### 4.2. Compiling the Module and Copying Resources

From the `project` directory, create the module output:

~~~bash
mkdir -p mods
javac -d mods --module-source-path src -m com.example.localeapp
~~~

Copy resources into the module output:

~~~bash
cp src/com.example.localeapp/com/example/localeapp/Messages*.properties \
   mods/com.example.localeapp/com/example/localeapp/
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force mods | Out-Null
javac -d mods --module-source-path src -m com.example.localeapp
Copy-Item -Path src/com.example.localeapp/com/example/localeapp/Messages*.properties -Destination mods/com.example.localeapp/com/example/localeapp/
~~~

After this step, verify both properties files are actually inside the module output directory. If they are missing from the module, `jlink` cannot generate or recover the application's translated content.

### 4.3. Creating the Custom Runtime

On Linux or macOS:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.example.localeapp,jdk.localedata \
      --include-locales=en,fr \
      --output runtime
~~~

On Windows PowerShell:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.localeapp,jdk.localedata --include-locales=en,fr --output runtime
~~~

The `runtime` output directory must not already exist when running `jlink`. If `runtime` was created earlier, pick a fresh output path or handle the old directory according to the project's build workflow.

### 4.4. Running with Java Inside the Custom Runtime

On Linux or macOS:

~~~bash
runtime/bin/java --module com.example.localeapp/com.example.localeapp.Main
~~~

On Windows PowerShell:

~~~powershell
.\runtime\bin\java.exe --module com.example.localeapp/com.example.localeapp.Main
~~~

Stdout on OpenJDK 24.0.2:

~~~text
Bonjour
12 345,67
fr_FR available: true
~~~

The first line proves the application's `Messages_fr.properties` resource bundle was retained and loaded. The second line proves French locale data in the runtime supports `NumberFormat`. The third line confirms `Locale.FRANCE` is in the created runtime's locale list.

The thousands separator character in the output is a narrow no-break space. Exact formatting results can change across JDK versions and locale data; test on the exact JDK used to release the runtime.

## 5. Inspecting Modules and Resources After Linking

After creating the image, inspect both modules and application behavior.

### 5.1. Checking the Module List

Run:

~~~bash
runtime/bin/java --list-modules
~~~

Confirm the presence of:

~~~text
com.example.localeapp
jdk.localedata
~~~

The version displayed after the `@` symbol depends on the JDK used to build the runtime.

If `jdk.localedata` is missing, re-check `--add-modules`. If the application module is missing, check the module name and `jlink`'s input module path.

### 5.2. Checking Resource Bundles

Run the application and confirm the string `Bonjour` is printed. If the resource is missing, `ResourceBundle` may throw `MissingResourceException` or fall back to an unintended language bundle.

When troubleshooting, check in order:

1. Is `Messages_fr.properties` in the source resources?
2. Did the build copy the file into the module output?
3. Does the module output/JAR contain the file at the exact package path?
4. Was the module owning the resource included in the `jlink` image?
5. Did any `--exclude-resources` plugin strip that file?
6. Are the base name and locale passed to `ResourceBundle` correct?

### 5.3. Checking Locale Data

Do not merely check that `jdk.localedata` is in the image. Invoke the locale APIs the application actually uses, with locales representative of product requirements.

Example:

~~~java
NumberFormat number = NumberFormat.getNumberInstance(Locale.FRANCE);
System.out.println(number.format(12345.67));
~~~

If the application needs dates, currencies, collation, or calendars, add tests for those APIs. A locale appearing in `Locale.getAvailableLocales()` does not by itself prove all business functionality has been tested.

## 6. `jlink` Options Related to Resources

| Option | Effect | Notes |
|---|---|---|
| `--add-modules` | Selects root modules to link | Adds modules containing code or locale data the application needs |
| `--include-locales` | Limits retained locale data | Requires `jdk.localedata` in `--add-modules` |
| `--exclude-resources` | Excludes resources by pattern | Can drop required properties, templates, or metadata |
| `--compress` | Compresses resources in the image | Compression does not mean removing resources |
| `--strip-debug` | Removes debug info | Does not replace selecting modules/resources |
| `--no-header-files` | Excludes header files from the image | Use when runtime does not need native development headers |
| `--no-man-pages` | Excludes man pages from the image | Does not affect application resource bundles |
| `--bind-services` | Links service provider modules and dependencies | Useful when app needs providers declared via `uses`/`provides` |

Do not enable `--exclude-resources` with broad patterns without testing. For example, excluding all properties files can strip application configuration and translations even when `jdk.localedata` still has full locale data.

If the application uses `ServiceLoader`, determine which providers must exist in the runtime. `--bind-services` can bring matching provider modules and their dependencies into the image when resolving service bindings. Still test the outcome with the actual application.

## 7. Distinguishing Resource Errors from Locale Data Errors

| Symptom | Common Root Cause Group | Resolution |
|---|---|---|
| `ResourceBundle` throws `MissingResourceException` | Bundle not copied, wrong base name, or module owning resource is absent from image | Check resource path and module artifact |
| App displays default text instead of translation | Locale-specific bundle missing or fallback triggered | Check `Messages_fr.properties` and passed locale |
| `NumberFormat`/`DateFormat` produces unexpected output | Needed locale data not linked or locale not included | Add `jdk.localedata` and suitable `--include-locales` |
| `jlink` reports `jdk.localedata module was not specified` | Used `--include-locales` without adding `jdk.localedata` to `--add-modules` | Add `jdk.localedata` |
| Properties file exists in source yet missing in image | Build did not copy resource or `exclude-resources` plugin dropped file | Check module output and plugin list |
| Works on full JDK, fails on custom runtime | Image lacks required module/resource or locale | Inspect module graph, resources, and locale APIs in the image |
| Some locales work, others do not | Included locale list does not cover requirements | Adjust BCP 47 tags and test mandatory locales |

Resource bundle errors and locale data errors can occur simultaneously yet must be handled separately. Adding `jdk.localedata` does not restore application translation files; copying translation files does not supply locale data for `NumberFormat` or `DateFormat`.

## 8. Workflow for Building a Runtime with All Required Data

1. List application modules and runtime dependencies.
2. List resources the application needs: properties, `ResourceBundle`, templates, schemas, and config files.
3. Verify the build copies resources into the proper module/JAR.
4. Determine supported locales from product requirements, not just the build machine's default locale.
5. Add `jdk.localedata` if extended locale data is needed.
6. Use `--include-locales` with appropriate BCP 47 tags.
7. Test resource-excluding plugins before using them.
8. Create the image in a fresh output directory.
9. Verify `java --list-modules` and resource bundles in the runtime.
10. Run number, date/time, collation, and translation formatting tests on the exact runtime image to be released.

If the application changes locales or adds new resources in the future, update the build/link configuration and re-test the runtime. A custom runtime is an artifact built from a specific set of modules and resources; it does not update itself when source or resources change.

## 9. Pre-Release Custom Runtime Checklist

- [ ] Application modules and mandatory dependencies are present in the image.
- [ ] Every module owning a required resource has been linked.
- [ ] Properties files, `ResourceBundle`s, and templates were copied into the module output/JAR.
- [ ] No `--exclude-resources` pattern accidentally removes needed resources.
- [ ] `jdk.localedata` is added if extended locale data is needed.
- [ ] `--include-locales` contains the locales the application must support.
- [ ] BCP 47 tags have been tested inside the runtime image.
- [ ] `ResourceBundle` returns expected translations.
- [ ] `NumberFormat`, `DateFormat`, `Collator`, or `Calendar` are tested per business logic.
- [ ] `java --list-modules` shows the required modules.
- [ ] Application runs successfully using the runtime image without relying on a JDK installed on the build machine.

## 10. References

- [Java SE 26 — jlink command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): creating runtime images, root modules, and link options.
- [Java SE 26 API — ResourceBundle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): bundle lookup, locales, and fallback mechanism.
- [Java SE 26 API — Locale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): locale identifiers and BCP 47 language tags.
- [Java SE 26 API — NumberFormat](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): locale-based number formatting.
- [Java SE 26 — jdk.localedata module](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.localedata/module-summary.html): module providing extended locale data.
