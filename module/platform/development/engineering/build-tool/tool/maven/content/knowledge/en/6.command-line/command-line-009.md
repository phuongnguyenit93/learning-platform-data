# Using `-e` and `-X` for Detailed Error Logs and Protecting Sensitive Data in Maven Logs

## 1. When Are More Detailed Logs Needed?

For most Maven runs, the default log level suffices: executed goals, plugin info, warnings, errors, and the final `BUILD SUCCESS` or `BUILD FAILURE` line. Occasionally, however, the log ends with a fairly generic message like:

```text
[ERROR] Failed to execute goal ... on project demo: ...
[ERROR] To see the full stack trace of the errors, re-run Maven with the -e switch.
[ERROR] Re-run Maven using the -X switch to enable full debug logging.
```

At that point, you need to see **where the error was thrown**, **what Maven/plugin configuration was actually applied**, or **why an artifact failed to resolve**. Maven provides two CLI switches:

- **`-e`, `--errors`:** displays additional execution error details, including **stack traces** of exceptions Maven catches for reporting. Useful for tracing `Caused by` chains and error locations when default messages are insufficient.
- **`-X`, `--debug`:** enables **debug logging** for Maven. Typically adds version/environment details, plugin loading, goal configuration, dependency resolution, classpaths, and plugin-specific diagnostics. Suitable for deep investigation; logs can be very long.

**Both flags only change the verbosity of logged output**—they do not fix bugs, upgrade plugins, or make a build pass. Nor are they **security tools**: the more detailed the log, the higher the risk of exposing internal information. Always consider who can access logs and where they are stored.

## 2. Comparing Common Log Levels

| Invocation | Purpose | Key Information | When to Use |
| --- | --- | --- | --- |
| `mvn clean verify` | Standard log level | Goal headers, INFO/WARNING/ERROR, and summary | First run, reproducing an issue |
| `mvn -e clean verify` | View exception details | Error messages plus full stack traces | Plugin or Maven failure with unclear cause |
| `mvn -X clean verify` | View deep debug output | Standard logs plus Maven/plugin debug details | Dependency, plugin, classpath, or complex config errors |
| `mvn -e -X clean verify` | Request both | Debug output and detailed error traces | When a single controlled deep diagnostic run is needed |
| `mvn -q clean verify` | Reduce normal logging | Mostly error messages | Low-noise runs; unsuitable for learning execution flow |
| `mvn -B -ntp clean verify` | Clean CI logs | Non-interactive, hides transfer progress | Automated builds; can combine with `-e` or `-X` |

`-B` (batch mode) and `-ntp` (no transfer progress) are **not debug switches**. They simply keep logs tidy or suitable for automation. `-q` shrinks logs whereas `-X` expands them; avoid combining conflicting log flags when learning to troubleshoot.

If the project uses Maven Wrapper, replace `mvn` with `./mvnw` on Linux/macOS or `.\mvnw.cmd` on Windows. `-e` and `-X` are passed through to the Maven instance launched by Wrapper.

## 3. A Java 17 Sample Project to Observe Errors Directly

Let's build a small project named `maven-log-lab`:

```text
maven-log-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── example/
                └── App.java
```

Complete `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>maven-log-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Initial `src/main/java/example/App.java`:

```java
package example;

public class App {
    public static void main(String[] args) {
        System.out.println("Log demo OK");
    }
}
```

Requires JDK 17+ and a compatible Maven installation. Check the environment with `mvn -version`, paying attention to the **Java version** and **Java home** Maven uses. From the directory containing `pom.xml`, run:

```bash
mvn -B -ntp clean verify
java -cp target/classes example.App
```

When the build succeeds, Maven prints `BUILD SUCCESS`. The second `java` command prints exactly:

```text
Log demo OK
```

Note: `mvn clean verify` does not invoke `main`; `Log demo OK` comes from the **separate `java` command**. The `verify` phase runs earlier lifecycle steps per project config, though it does not prove all test types ran if any were skipped by configuration.

### Intentionally Triggering a Compilation Error

Replace the **entire** contents of `App.java` with:

```java
package example;

public class App {
    public static void main(String[] args) {
        System.out.println(missingMessage);
    }
}
```

`missingMessage` is undeclared. With the file exactly as shown, that identifier sits on line 5, starting at column 28. Rerun:

```bash
mvn -B -ntp clean verify
```

An illustrative log excerpt (omitting intermediate lines and using an example path):

```text
[INFO] --- compiler:3.13.0:compile (default-compile) @ maven-log-lab ---
[ERROR] COMPILATION ERROR :
[ERROR] /work/maven-log-lab/src/main/java/example/App.java:[5,28] cannot find symbol
[ERROR]   symbol:   variable missingMessage
[ERROR]   location: class example.App
[INFO] BUILD FAILURE
[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile (default-compile) on project maven-log-lab: Compilation failure
```

Read the specific message first: **`App.java:[5,28] cannot find symbol`**, along with `symbol: variable missingMessage`. This is a Java compilation error you can fix immediately on line 5. `BUILD FAILURE` is just the summary, and `Failed to execute goal` indicates which goal stopped. When the message is already this clear, **there is no need to turn on `-X`**.

## 4. Using `-e` to Trace the Cause Chain

When standard logs report a Maven/plugin failure without enough detail, rerun the **exact same phase and conditions** with `-e`:

```bash
mvn -B -ntp -e clean verify
```

In a Java compilation failure, the `cannot find symbol` lines remain the most useful diagnostic. `-e` adds stack traces for exceptions thrown by Maven or the plugin. Example **structurally abridged output**:

```text
[ERROR] Failed to execute goal ...:compile ... : Compilation failure
org.apache.maven.lifecycle.LifecycleExecutionException: ...
    at org.apache.maven.lifecycle.internal...
Caused by: org.apache.maven.plugin.compiler.CompilationFailureException: ...
    at org.apache.maven.plugin.compiler...
```

Class names and stack-trace line numbers vary across Maven and plugin versions. Do not memorize them. Instead, look for:

1. **The specific error message above the trace:** which file, goal, dependency, or test failed.
2. **The outermost exception:** typically shows Maven failing while managing a goal or lifecycle.
3. **Deeper `Caused by:` entries:** can reveal root causes inside a plugin, Java, HTTP/TLS, classloading, or plugin execution.
4. **The first stack frame belonging to your code or the relevant plugin:** helps pinpoint where to investigate.

A stack trace may contain multiple nested `Caused by` clauses, each wrapping the one below; do not treat each wrapper as an independent bug. Not every failing build produces an exception more informative than the compiler/test message earlier in the log.

**Practical rule:** prioritize actionable messages (such as `cannot find symbol`, `Could not resolve artifact`, or the failing test name) over a long stack trace that merely says `LifecycleExecutionException`.

## 5. Using `-X` to Inspect Plugin, Dependency, and Environment Details

If `-e` does not explain why Maven chose a plugin/version, which classpath it built, which repository it queried for a dependency, or which configuration it read, enable debug mode:

```bash
mvn -B -ntp -X clean verify
```

Logs will include many `[DEBUG]` lines, potentially showing:

- Maven and Java versions, OS details, and paths for Maven home, Java home, and the local repository.
- Repository/mirror selection, artifact downloads, and dependency/plugin resolution. For resolution failures, look for artifact coordinates and actual connection or missing-artifact messages.
- Plugin class realm / classpath assembly and associated dependencies, helpful for `ClassNotFoundException` or `NoClassDefFoundError`.
- Goal/plugin configuration executed by Maven. Many plugins print resolved parameter values.
- Additional stack traces or diagnostics depending on the error and version.

Example keywords to **search for in logs** (exact wording varies by Maven version):

```text
[DEBUG] ...
[INFO] --- compiler:3.13.0:compile (default-compile) @ maven-log-lab ---
[ERROR] Could not resolve dependencies for project ...
[ERROR] Caused by: ...
```

When debugging dependencies, analyze systematically:

1. **Which artifact?** `groupId:artifactId:version` plus type/classifier if any.
2. **Where did Maven look?** Configured repositories and mirrors; URLs or hostnames may be internal data requiring redaction before sharing.
3. **Network issue or bad coordinates?** `Unknown host`, `401/403`, `PKIX path building failed`, and `Could not find artifact` each point to different fixes. HTTP status codes are examples; inspect the full cause.
4. **What is the effective configuration?** Parent POM, dependency management, plugin management, profiles, and `settings.xml` can produce behavior different from a single POM viewed in isolation.

For JDK issues, compare `mvn -version` against `maven.compiler.release`, Maven Toolchains (if used), and `JAVA_HOME`. For test failures, usually inspect `target/surefire-reports` before reaching for `-X`.

**Never enable `-X` by default for all CI builds.** Debug mode inflates log volume, can slow builds in log-heavy environments, buries the main error, and increases the amount of data requiring protection and storage.

## 6. Choosing a Diagnostic Strategy with Minimal Overhead

Decision flow:

```text
Build fails
    |
    v
Read default error and failing goal
    |
    +-- Specific message present? --> Fix root cause, rerun
    |
    +-- Unclear --> Rerun with -e
                        |
                        +-- Stack trace explains it? --> Fix, rerun
                        |
                        +-- Need config/dependency/plugin details? --> -X in a controlled environment
                                                                          |
                                                                          v
                                                                 Review log, redact data,
                                                                 share only needed excerpt
```

| Symptom | Start With | Why |
| --- | --- | --- |
| `cannot find symbol` at `App.java:[5,28]` | Default log | Compiler already pinpoints the location and missing symbol. |
| `NullPointerException` inside a plugin with unclear origin | `-e` | Stack trace locates the plugin/calling code. |
| `Could not resolve dependencies` suspecting mirror/profile/classpath | Default log, then `-X` if needed | Debug reveals resolution paths and effective configuration. |
| Test failure with clear test name and assertion | Test report + normal log | Avoid drowning in unrelated debug noise. |
| Maven using an unexpected JDK | `mvn -version`, then `-X` if needed | Verify the JVM before analyzing classpaths/plugins. |
| Error does not reproduce in CI | Compare command, JDK, profiles, settings, and env vars (**secrets masked**) | Spot environment differences before expanding logs. |

When rerunning for diagnostics, keep code, POM, profiles, JDK, and build command unchanged; only add `-e` or `-X`. Changing several things at once obscures why the result changed. Still, in builds using snapshot dependencies, remote repositories, or flaky tests, outcomes can vary; record environment details for comparison.

## 7. What Data Can Be Exposed in Maven Logs?

`-X` exposes extra detail about runtime configuration. Maven plugins are executable code that can log arbitrarily. Hence, **Maven and its plugins cannot guarantee all secrets are automatically masked**. Categories to review:

| Data Category | Examples That May Appear | Why Sensitive |
| --- | --- | --- |
| Credentials/secrets | API tokens, repository passwords, private keys, cookies, Authorization headers | Can grant unauthorized system access. |
| Maven config | Certain plugin parameters, `-D...`, `settings.xml`, repository IDs/URLs | Can leak private settings or secrets if passed improperly. |
| Infrastructure | Internal hostnames, hosts/proxies, ports, server paths | Reveals internal topology and service names. |
| Identifiers | Usernames in `/home/<user>`, workspace paths, account names | Can identify users or internal project layouts. |
| Code and project data | Private artifact coordinates, module paths, test data, exception messages | Can expose unpublished products or business data. |
| CI/CD | Script command lines, environment variables, artifact log paths, job metadata | Easily spreads from terminal logs to artifacts and log archives. |

Risk is not limited to `[DEBUG]` lines: an `[ERROR]` line can also include private URLs, usernames, or server response details. `-e` stack traces can expose file paths or data embedded in plugin exception messages.

**Important option warning:** Never pass tokens or passwords directly in commands such as `-Dtoken=SECRET_VALUE`, because shell history, process lists, or CI systems may record command arguments. Use CI secret stores and proper Maven/settings/plugin credential mechanisms; even then, verify that plugins do not echo secrets into logs.

## 8. Risks from `settings.xml`, Maven Help Plugin, and Effective Logs

Maven reads user configuration from `~/.m2/settings.xml`, including server credentials, mirrors, proxies, and profiles. These authenticate against artifact repositories and control dependency resolution; **never attach a raw `settings.xml` to an issue**.

The `help:effective-settings` goal prints merged settings. Per official Maven Help Plugin documentation, its `showPasswords` parameter defaults to `false`, meaning the plugin attempts to redact passwords in the output. Even so, do not assume this **guarantees all output is safe to publish**: internal URLs and other details can still appear, and third-party plugins have their own logging behavior.

Never set `showPasswords=true` to collect evidence or file bug reports. Do not post values from `settings.xml`, `toolchains.xml`, environment variables, or Maven CLI properties publicly if they hold private details. When checking configurations, extract only the **non-sensitive portion** relevant to the error, replacing repository/mirror IDs or hostnames with neutral labels.

If your environment uses Maven password encryption, do not treat encrypted password strings as safe to share freely; protect both configuration files and decryption keys.

## 9. Saving Logs Locally Without Accidentally Leaking Them

In a private environment, use Maven's `-l` (or `--log-file`) flag to write logs to a file:

```bash
mvn -B -ntp -e -l maven-errors.log clean verify
```

When deep debugging is needed, enable it only in a controlled environment:

```bash
mvn -B -ntp -X -l maven-debug.log clean verify
```

`-l` writes Maven-managed build output to the specified file. Relative paths in the example resolve from the working directory where Maven runs. External processes or tools writing their own files may need separate log collection. **Log files can contain secrets**, so never push them to Git automatically, publish them as public artifacts, or paste them unedited into chat.

If logs reside inside the project directory, add diagnostic log filenames to `.gitignore`:

```gitignore
/maven-errors.log
/maven-debug.log
```

`.gitignore` only reduces the risk of **accidentally committing untracked files**; it does not protect files from anyone with disk read access, does not remove already-tracked files from history, and does not stop CI from uploading logs. In CI, restrict artifact access permissions, retention periods, and viewers. Store full logs in restricted storage and share only reviewed excerpts.

Note: if you run `mvn clean` while writing logs **inside `target/`**, the clean plugin can delete that directory mid-build; with `-l`, store logs outside directories wiped by the clean lifecycle. Avoid placing logs in build artifact folders that are automatically published.

## 10. Checklist for Reviewing and Redacting Logs Before Sharing

Treat debug logs as potentially sensitive until verified. Practical workflow:

1. **Generate logs in a trusted environment:** try `-e` first; only enable `-X` when necessary. Avoid enabling excessive plugin logging unrelated to the issue.
2. **Select only the needed excerpt:** the redacted build command, `BUILD FAILURE`, the failing goal, the root error message, and the directly relevant stack-trace/DEBUG lines. Rarely is the entire log needed.
3. **Inspect all places where private data may appear:** `-D...` arguments, URLs with userinfo or query tokens, headers, credentials, file paths, repository hostnames, proxies, usernames, environment details, test data, and custom exception messages.
4. **Replace real values with neutral placeholders:** `[REDACTED_TOKEN]`, `[INTERNAL_REPO]`, `[LOCAL_PATH]`; preserve useful diagnostic structure such as `401`, exception types, and publicly sharable artifact coordinates.
5. **Re-read the redacted excerpt from top to bottom:** check for repeated occurrences, URL-encoded/base64 strings, and multi-level stack traces. Regexes or automated masking tools can miss items; always review manually.
6. **Send only through approved channels:** if full unredacted logs are needed for internal triage, store and share them with access controls matching project policy, never in public issues.

Example redacted log excerpt:

```text
$ mvn -B -ntp -e clean verify
[INFO] --- compiler:3.13.0:compile (default-compile) @ maven-log-lab ---
[ERROR] [LOCAL_PATH]/src/main/java/example/App.java:[5,28] cannot find symbol
[ERROR]   symbol:   variable missingMessage
[ERROR]   location: class example.App
[ERROR] Failed to execute goal ...:compile ... : Compilation failure
[INFO] BUILD FAILURE
```

This excerpt retains the **goal, file, line/column, and root error** while removing the local absolute path. For repository errors, a redacted log can keep messages like `HTTP 401 from [INTERNAL_REPO]` so recipients understand the error category without exposing hostnames or tokens. Never put realistic-looking fake secrets in public examples.

### If a Log Containing Secrets Was Accidentally Shared

Respond according to the actual risk: **revoke/rotate the exposed secret**, restrict or delete copies of the log wherever possible, trace where the log may have been mirrored, and audit credential usage if appropriate. Deleting a single message **does not guarantee** all copies, caches, or histories are gone. Follow your organization's secret-incident procedure.

## 11. Reading Debug Logs Without Getting Lost in Noise

A structured reading approach:

- Start from `BUILD FAILURE` and identify the failing project. In a multi-module reactor, inspect `Reactor Summary` to see which modules had SUCCESS/FAILURE/SKIPPED; do not assume the last module printed in the log is the only failure.
- Locate the `--- plugin:version:goal (...) @ artifact ---` line immediately preceding the error cluster. This anchors your reading window.
- Inside the `[ERROR]` block, pick the **first specific actionable message**: filename/line, artifact coordinates, test name, HTTP code, or meaningful `Caused by`.
- If `-e` was enabled, read the `Caused by` chain top-to-bottom, watching for the deepest cause **relevant to the issue**. A deeper exception is not always more actionable if it is just a generic low-level wrapper.
- With `-X`, filter around the failing project, plugin, and `[DEBUG]` lines near the failing goal to verify classpaths and configuration. Seeing many unrelated DEBUG lines is normal.
- Compare the **exact command and environment** between normal and debug runs. `-X` does not alter classpaths or dependencies, though remote artifact state or external conditions can change between runs.

Avoid jumping to conclusions: `[ERROR] BUILD FAILURE` does not mean Java compilation failed; a `ClassNotFoundException` inside a plugin may stem from plugin dependencies/class realms rather than application code; `401 Unauthorized` from a repository requires checking credentials, repository IDs/mirrors, and network permissions; for `test failed`, check test reports first.

## 12. Practice Exercises with Answers

**Exercise 1.** `mvn clean verify` reports `App.java:[5,28] cannot find symbol`. Do you need `-X` right away?  
**Answer:** No. The error already pinpoints the file, line, and missing symbol; fix `missingMessage` in the Java source first.

**Exercise 2.** Maven logs `Failed to execute goal`, and a plugin throws an exception without an obvious cause. What do you enable?  
**Answer:** Try `-e` first to get stack traces and check `Caused by`. If you still need to inspect configuration/plugins/dependencies, consider `-X`.

**Exercise 3.** Does `-X` automatically mask all credentials so logs can be posted in public issues?  
**Answer:** No. Maven core and individual plugins can log arbitrary details; always inspect and redact logs manually and restrict log storage.

**Exercise 4.** Why shouldn't you run `mvn -X -l target/debug.log clean verify` when you want to keep the log file?  
**Answer:** The `clean` lifecycle can delete `target/` during the build; place logs outside directories removed by `clean`.

**Exercise 5.** `.gitignore` contains `/maven-debug.log`. Does that guarantee the log can never leak?  
**Answer:** No. `.gitignore` does not stop local users from reading the file, does not affect files already tracked by Git, and does not control CI artifact uploads.

**Exercise 6.** Why is `mvn -q clean verify` poor for learning the sequence of goals Maven runs?  
**Answer:** Quiet mode suppresses most INFO lines showing goal execution milestones; use normal logging or `-e` for diagnostics.

**Exercise 7.** Maven Help Plugin `help:effective-settings` masks passwords by default. Can you publish its entire output?  
**Answer:** Not safely. Output may still include repository hostnames, proxies, local paths, and internal config; inspect and redact sensitive fields, and avoid enabling `showPasswords=true`.

**Exercise 8.** After fixing `App.java`, how do you confirm the error is resolved?  
**Answer:** Rerun `mvn -B -ntp clean verify` in the same environment and verify `BUILD SUCCESS`. Then run `java -cp target/classes example.App` with the fixed code to check stdout. For example, replacing `missingMessage` with `"Log demo OK"` prints `Log demo OK`.

## 13. Real-World Error Investigation Checklist

- [ ] Record the `mvn`/`mvnw` command, Maven/JDK versions, project/module, and failing goal.
- [ ] Read normal error messages and locate the specific error before increasing log verbosity.
- [ ] Use `-e` when Maven/plugin stack traces are needed; capture the relevant `Caused by` chain.
- [ ] Use `-X` only when you need to inspect classpaths, dependency resolution, or plugin configuration.
- [ ] Store detailed logs in a protected location, outside directories wiped by `clean` or auto-published.
- [ ] Before sharing, review file paths, URLs, credentials, `-D` properties, environment variables, and test data.
- [ ] Redact sensitive values, retain diagnostic evidence, and re-read the entire excerpt.
- [ ] After fixing, rerun the same command without debug flags to confirm a normal build succeeds.

## Official Documentation

- [Apache Maven 3.9.11 — Maven CLI Options Reference](https://maven.apache.org/ref/3.9.11/maven-embedder/cli.html): meanings of `-e, --errors`, `-X, --debug`, `-l, --log-file`, `-q`, `-B`, and `-ntp`.
- [Apache Maven Help Plugin — help:effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): effective settings and `showPasswords` defaulting to `false`.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, plugin goals, and interpreting build results.

**Core principle:** read normal logs first, use `-e` to understand exceptions, and use `-X` to inspect deeper technical context. Detailed logs are valuable diagnostic tools, as well as data that must be protected, scoped down, and redacted before sharing.
