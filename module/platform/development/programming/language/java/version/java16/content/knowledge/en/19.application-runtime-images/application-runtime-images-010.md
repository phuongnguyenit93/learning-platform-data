# Balancing Runtime Size with Required Locales, Charsets, and Diagnostic Tools

## 1. Why Does a Runtime Image Need to Be Balanced?

`jlink` allows creating a runtime image containing only the modules and resources an application needs. A smaller image is convenient for distribution, reduces download size, and lowers the number of components to manage. However, removing modules purely to reduce size can strip out locale data, charset converters, or diagnostic tools needed in operations.

When designing a runtime, categorize requirements into three groups:

- **Locale:** formatting data for dates, times, numbers, currencies, collation rules, and regional language conventions.
- **Charset:** character encodings/decoders required to read and write data from external systems.
- **Diagnostics:** tools for observing the JVM, collecting process information, and recording events during incident investigation.

Not every application needs all three groups. Identify requirements from actual features, build the corresponding image, and test on the exact runtime to be released.

## 2. Commonly Involved Modules

| Requirement | Module to consider | Role |
| --- | --- | --- |
| Extended locale data | `jdk.localedata` | Provides locale data beyond the US locale |
| Additional charsets | `jdk.charsets` | Provides charsets not included in `java.base` |
| JVM diagnostic tools | `jdk.jcmd` | Provides tools such as `jcmd`, `jps`, and `jstat` |
| Java Flight Recorder | `jdk.jfr` | API for recording and reading Flight Recorder events |
| JVM management | `jdk.management` | JDK-specific management interfaces |
| JMX management agent | `jdk.management.agent` | JMX management agent when required by the application |
| Graphical monitoring UI | `jdk.jconsole` | JConsole tool, needed only when operations actively use it |

Each JDK module above has a specific purpose. Do not include all of them in every runtime. For example, a headless web application usually does not need `jdk.jconsole`; an application using only UTF-8 usually does not need `jdk.charsets`.

## 3. Locale Data and the jdk.localedata Module

`java.base` provides the foundational data required for the default locale and US locale. The `jdk.localedata` module provides locale data for other locales. If the application must format Vietnamese, Japanese, French, or other regions, verify which locales the application actually uses.

`jlink` includes the `--include-locales` plugin to restrict which locale data is placed into the runtime image. Values are BCP 47 language tags supporting locale matching according to RFC 4647. When using this plugin, you must add `jdk.localedata` to the root modules.

Example for an application requiring Vietnamese (Vietnam) and English (US):

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.app,jdk.localedata --include-locales=vi-VN,en-US --compress=zip-6 --no-header-files --no-man-pages --output build\runtime
~~~

In this example:

- `com.example.app` is the application module.
- `jdk.localedata` provides locale data beyond US.
- `--include-locales=vi-VN,en-US` restricts locale data to what is needed.
- `--compress=zip-6` compresses resources in the runtime image using the current compression level.
- `--no-header-files` and `--no-man-pages` omit native header files and man pages not needed for an application runtime.

If the application needs multiple locales, list the language tags to support. You can use patterns supported by RFC 4647 when deployment requirements cover a locale group; avoid broad wildcards if size reduction is a goal.

If `jdk.localedata` is omitted, specifying `--include-locales` alone cannot supply the missing locale data. If `jdk.localedata` is added without restricting locales, the image may carry more locale data than needed.

## 4. Testing Locales After Creating the Runtime

Do not merely confirm that `jdk.localedata` is in the image. Test the operations the application actually performs:

~~~java
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class LocaleSmokeTest {
    public static void main(String[] args) {
        Locale vietnamese = Locale.forLanguageTag("vi-VN");
        Locale englishUs = Locale.forLanguageTag("en-US");

        System.out.println(
                NumberFormat.getCurrencyInstance(vietnamese)
                        .format(1234567.89));

        System.out.println(
                DateTimeFormatter.ofLocalizedDate(
                        java.time.format.FormatStyle.LONG)
                        .withLocale(vietnamese)
                        .format(LocalDate.of(2026, 11, 27)));

        System.out.println(
                NumberFormat.getCurrencyInstance(englishUs)
                        .format(1234567.89));
    }
}
~~~

Run the program using the `java` executable inside the runtime image and verify the output meets UI/business requirements. You should also check:

- Decimal, grouping, and currency formatting.
- Date/time and month-name formatting.
- String comparison/sorting if the application uses `Collator`.
- Locales selected from configuration or user preferences.
- Fallback behavior when a locale is absent from the packaged list.

Do not assert formatted strings against a fixed exact literal if the application supports multiple JDK versions or runtime vendors. Verify semantics and required display expectations.

## 5. Standard Charsets and the jdk.charsets Module

`java.base` provides commonly used standard charsets, including UTF-8 and UTF-16. The `jdk.charsets` module adds charsets not present in `java.base`, including several multi-byte and vendor-specific encodings.

If the application exchanges data solely in UTF-8, adding `jdk.charsets` is typically unnecessary. Add this module only when a supported integration or data format requires a charset outside `java.base`.

Example adding the charset module to the runtime:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.app,jdk.charsets --compress=zip-6 --no-header-files --no-man-pages --output build\runtime
~~~

Before adding the module, verify the actually needed charsets via the API:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class CharsetSmokeTest {
    public static void main(String[] args) {
        System.out.println(StandardCharsets.UTF_8.name());
        System.out.println(Charset.isSupported("UTF-8"));

        String requiredCharset = "UTF-8";
        if (!Charset.isSupported(requiredCharset)) {
            throw new IllegalStateException(
                    "Missing charset: " + requiredCharset);
        }
    }
}
~~~

If an integration requires a specific charset outside `java.base`, replace `UTF-8` in the example with the charset name agreed upon by the target system, then check `Charset.isSupported` on the runtime image.

## 6. Specify Charsets Explicitly When Reading and Writing Data

Do not let file reading/writing depend implicitly on the machine's default charset. Specify the charset explicitly at data boundaries:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class TextFileExample {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("data", "message.txt");

        Files.writeString(
                file,
                "Xin chào Java",
                StandardCharsets.UTF_8);

        String content = Files.readString(
                file,
                StandardCharsets.UTF_8);

        System.out.println(content);
    }
}
~~~

UTF-8 is a standard charset included in `java.base`. JDK 18 and later default to UTF-8 per JEP 400, but applications needing compatibility with Java 16 runtimes or differently configured environments should still specify the charset explicitly. This ensures results do not depend on operating system or machine configuration.

The `jdk.charsets` module is not a fix for mojibake caused by reading files with the wrong charset. First determine the actual encoding of the data and decode using the matching charset; add the module only when that charset is not in `java.base`.

## 7. JVM Diagnostic Tools and the jdk.jcmd Module

A minimal runtime image may lack commands used for incident investigation. The `jdk.jcmd` module provides diagnostic tools such as `jcmd`, `jps`, and `jstat`.

These commands are useful in operational environments:

- `jcmd` sends diagnostic commands to a running JVM and retrieves information such as VM version, status, or troubleshooting data.
- `jps` lists Java processes observable by the current user.
- `jstat` monitors selected JVM metrics.

If operations staff need to run tools directly from the runtime image, include `jdk.jcmd`:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.app,jdk.jcmd --compress=zip-6 --no-header-files --no-man-pages --output build\diagnostic-runtime
~~~

After creating the image, inspect the commands actually present in the `bin` directory:

~~~powershell
Get-ChildItem build\diagnostic-runtime\bin
~~~

Do not assume simply adding the module preserves all native commands. If `--strip-native-commands` is used, native commands may be removed from the image; omit that option in diagnostic images and verify that required tools still exist.

## 8. Java Flight Recorder and JVM Management

`jdk.jfr` provides the Java Flight Recorder API for recording JVM and application events. If the application calls the JFR API directly or operations need to record/read events using the distributed runtime, evaluate including this module.

Example creating an image with the JFR API and diagnostic tools:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.app,jdk.jcmd,jdk.jfr,jdk.management --compress=zip-6 --no-header-files --no-man-pages --output build\observability-runtime
~~~

Add `jdk.management.agent` only if the application truly requires the JMX management agent, such as supporting remote administration under configured security policies. Add `jdk.jconsole` only if operations have a need for the graphical monitoring tool and the target runtime supports it.

In many production systems, a sensible choice is to keep the application runtime lean and use a compatible tooling JDK from an administrative environment to run diagnostic commands. Every user machine does not necessarily need to receive development tools or monitoring GUIs.

## 9. Do Not Strip Data Needed for Incident Investigation

Several size-reduction options affect diagnostic capabilities:

| Option | Effect | When to use |
| --- | --- | --- |
| `--compress=zip-6` | Compresses resources inside the image | Often a balanced choice; re-measure image size and startup time |
| `--no-header-files` | Omits headers meant for native development | Usually suitable for runtimes used only to run applications |
| `--no-man-pages` | Omits tool man pages | Suitable for end-user distributed images |
| `--strip-debug` | Strips debug info such as source file and line numbers from class files | Use only when losing part of stack trace and debugger info is acceptable |
| `--strip-native-commands` | Removes native commands from the runtime image | Do not use if `jcmd` or native tools must be invoked from the image itself |

In particular, `--strip-debug` can cause stack traces to lack source file names and line numbers for stripped classes. If operations rely on stack traces or debuggers to analyze failures, preserve debug information in diagnostic images.

You can maintain two runtime configurations:

- **Production image:** contains only the modules and locales/charsets required for features; optimized for size after testing.
- **Diagnostic image:** adds `jdk.jcmd`, `jdk.jfr`, and needed management modules; keeps native commands and debug information according to investigation requirements.

Both images can use the same application code and build pipeline, but each must be tested separately to avoid unexpected differences.

## 10. Example of Selecting Modules Based on Needs

An application with main module `com.example.app` needs Vietnamese and US English locales, uses only UTF-8, and wants to retain basic diagnostic tools in the image:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.app,jdk.localedata,jdk.jcmd,jdk.jfr --include-locales=vi-VN,en-US --compress=zip-6 --no-header-files --no-man-pages --output build\runtime
~~~

If the application also needs charsets outside `java.base`, add `jdk.charsets` after confirming via tests. If diagnostic tools are not needed in the runtime, omit `jdk.jcmd` and `jdk.jfr` to reduce distributed components.

When creating a diagnostic image, avoid `--strip-native-commands` and consider omitting `--strip-debug`. When creating a production image, enable strip options only after clearly identifying the diagnostic capabilities the system still requires.

## 11. Measuring Image Size and Verifying Runtime Contents

Do not evaluate an image purely by module count. Size depends on modules, locale resources, charsets, native libraries, compression level, and build platform.

On Windows PowerShell, measure total file size in the image:

~~~powershell
$bytes = (Get-ChildItem build\runtime -Recurse -File |
    Measure-Object -Property Length -Sum).Sum
"Runtime size: {0:N1} MiB" -f ($bytes / 1MB)
~~~

Then view linked modules:

~~~powershell
build\runtime\bin\java.exe --list-modules
~~~

For runtimes with diagnostic tools, inspect the `bin` directory to confirm `jcmd` and required commands exist. For localized runtimes, run a date/time and number formatting program for each selected locale. For charset runtimes, run read/write checks with the actual encodings.

Record the image size and smoke test results for each build profile. Whenever updating the JDK or dependencies, re-run verification because the module graph and runtime contents can change.

## 12. Pre-Release Checklist

- Identify the locales users actually need and add `jdk.localedata` when required.
- Use `--include-locales` with appropriate BCP 47 tags; do not package all locales without reason.
- Identify charsets for each integration; prefer explicit UTF-8 and add `jdk.charsets` only when charsets outside `java.base` are required.
- Identify diagnostic tools needed inside the runtime; add `jdk.jcmd`, `jdk.jfr`, or management modules appropriately.
- Do not strip native commands if diagnostic tools must run from the image.
- Do not strip debug information if line numbers and source files are needed in stack traces or debuggers.
- Check modules with `--list-modules` and inspect actual executables in the `bin` directory.
- Run locale, charset, service, and application feature tests on the final image.
- Measure image size on the exact platform to be distributed.
- Maintain a plan to update the runtime image when upgrading the JDK or dependencies.

**Remember:** A small runtime needs the right data and tools for its operating environment. `jdk.localedata` with `--include-locales` constrains locales; `jdk.charsets` is needed only when using charsets outside `java.base`; `jdk.jcmd` and `jdk.jfr` support diagnostics. Measure size, verify modules, and run smoke tests on the actual runtime image before releasing.

## Official References

- [The jlink Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [JDK 26 Module Summary](https://docs.oracle.com/en/java/javase/26/docs/api/)
- [The jcmd Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Java Flight Recorder — JDK 26](https://docs.oracle.com/en/java/javase/26/jfapi/flight-recorder-api-programming-guide.pdf)
