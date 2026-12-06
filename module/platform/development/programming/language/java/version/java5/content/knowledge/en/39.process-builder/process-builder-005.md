# Reading and Modifying Subprocess Environment Variables

## 1. What Is a Process Environment?

Every process typically receives a set of environment variables when launched. These variables are string name-value pairs used to pass configuration from the parent process to the subprocess without placing every detail on the command line.

Common examples:

- `PATH`: directories where the operating system searches for executables.
- `HOME` or `USERPROFILE`: user directory.
- `LANG` and locale variables: language, formatting rules.
- `TEMP` or `TMP`: temporary directory.
- `APP_MODE`: execution mode defined by the application.
- `DATABASE_URL`: service address the subprocess needs to connect to.

`ProcessBuilder` allows reading and modifying the environment that will be passed to the subprocess. The `environment()` API returns a modifiable `Map<String, String>`. Changes to this map apply to processes launched by that builder.

This lesson focuses on how to read the current environment, add/override/remove variables, control inheritance, verify differences between parent and child environments, and avoid OS-dependent bugs. `ProcessBuilder` and its environment API have existed since Java 5 and are still used in modern Java.

After this lesson, you will be able to:

- Distinguish `System.getenv()` from `ProcessBuilder.environment()`.
- Read, add, override, and remove subprocess environment variables.
- Understand when configuration takes effect.
- Control inherited environment or build an allowlist.
- Recognize variable naming and path differences across operating systems.
- Distinguish environment variables from system properties.
- Avoid command interpolation bugs and secret leaks.
- Manage output, launch failures, and process lifecycle.
- Write examples compatible with Java 5 syntax.

## 2. Distinguishing System.getenv() and ProcessBuilder.environment()

The two APIs serve different purposes:

| API | Scope | Modifiable? |
| --- | --- | --- |
| `System.getenv()` | Environment of the current Java process | No; read-only map |
| `System.getenv(name)` | Read one environment variable of the current process | No corresponding setter API |
| `ProcessBuilder.environment()` | Environment that will be passed to processes launched by the builder | Yes; map is allowed to be modified |

`System.getenv()` is not the place to modify the parent environment. Java does not provide a standard API to modify the current process's environment after the JVM has started.

Each `ProcessBuilder` is created with a copy of the current environment. Modifying the map returned by `environment()` only adjusts the launch configuration of that builder. It does not change `System.getenv()` and does not update the environment of the shell or application that launched the JVM.

~~~java
import java.util.Map;

Map<String, String> current = System.getenv();
String path = System.getenv("PATH");

ProcessBuilder builder =
        new ProcessBuilder("some-tool", "--version");

Map<String, String> childEnvironment = builder.environment();
childEnvironment.put("APP_MODE", "test");

System.out.println(System.getenv("APP_MODE")); // không bị builder thay đổi
System.out.println(childEnvironment.get("APP_MODE")); // test
~~~

The variable name `PATH` in the example illustrates reading on some operating systems. On systems with different variable naming rules, pay attention to casing and actual variable names.

## 3. Where Is the Initial Environment Inherited From?

When creating a `ProcessBuilder`, its environment is initially initialized from the current Java process's environment. This ensures the subprocess usually receives essential variables such as PATH, user directory, locale, and runtime configuration.

~~~java
ProcessBuilder builder =
        new ProcessBuilder("some-tool", "--version");

Map<String, String> environment = builder.environment();

String inheritedPath = environment.get("PATH");
String inheritedHome = environment.get("HOME");
~~~

Do not assume every operating system has the same variable names. Windows often uses `USERPROFILE` instead of `HOME` in some configurations; environment variables can also differ by shell, account, and how a service is launched.

The inherited environment is a convenient starting point, not a contract that every variable will always exist. Always handle the case where `get(name)` returns `null`.

## 4. Reading a Variable in the Environment to Be Passed to the Subprocess

Use `get()` on the environment map to verify configuration before calling `start()`:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

Map<String, String> environment = builder.environment();
String mode = environment.get("APP_MODE");

if (mode == null || mode.length() == 0) {
    environment.put("APP_MODE", "default");
}
~~~

`get()` returns `null` when the variable is absent from the map. An empty string is a different value from an absent variable. If business rules treat both cases as unconfigured, check explicitly as in the example.

Do not use `System.getProperty("APP_MODE")` to read an environment variable. System properties and environment variables are two separate mechanisms:

- System properties are read via `System.getProperty()`, typically passed via JVM options or set within the process.
- Environment variables are read via `System.getenv()` and inherited from the operating system environment.

## 5. Adding or Overriding Variables with put()

Use `put(name, value)` to add a new variable or replace an existing value:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("report-tool", "--generate");

Map<String, String> environment = builder.environment();

environment.put("APP_MODE", "production");
environment.put("REPORT_FORMAT", "json");
environment.put("REPORT_TIMEOUT", "30");
~~~

If the variable name already exists, the old value in the builder's environment is replaced with the new value. The override only applies to processes launched through the builder; it does not modify the parent Java process's environment.

Environment variables are always represented as strings. If a setting is a number, boolean, or enum, convert it to a string with a clear convention and parse it back in the subprocess.

~~~java
int timeoutSeconds = 30;
boolean traceEnabled = false;

Map<String, String> environment = builder.environment();
environment.put("APP_TIMEOUT_SECONDS",
        String.valueOf(timeoutSeconds));
environment.put("APP_TRACE",
        String.valueOf(traceEnabled));
~~~

Do not pass arbitrary objects relying on their default `toString()`. Define a stable configuration format that is easy to validate and compatible across program versions.

## 6. Removing Variables with remove()

Use `remove(name)` when the subprocess should not receive an inherited variable:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("build-tool", "package");

Map<String, String> environment = builder.environment();
environment.remove("UNWANTED_OPTION");
environment.remove("APP_DEBUG");
~~~

If the variable does not exist, `remove()` does not cause an error and does not affect other variables.

Removing a variable from the child environment can be important when that variable alters program behavior, such as enabling debug mode, specifying proxy configuration, or selecting an unwanted profile. Before removing, you must know whether the subprocess and any intermediate executables depend on that variable.

Do not arbitrarily remove `PATH`, `SystemRoot`, temporary directories, or essential runtime variables. Specific impacts depend on the operating system and the program being run.

## 7. Validating the Environment Before Launching

You can check required variables and fail early if configuration is missing:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("deploy-tool", "--apply");

Map<String, String> environment = builder.environment();

String target = environment.get("DEPLOY_TARGET");
String token = environment.get("DEPLOY_TOKEN");

if (target == null || target.length() == 0) {
    throw new IllegalStateException(
            "Missing DEPLOY_TARGET environment variable");
}

if (token == null || token.length() == 0) {
    throw new IllegalStateException(
            "Missing DEPLOY_TOKEN environment variable");
}
~~~

Checking beforehand surfaces configuration errors in the parent process with a clear message, instead of letting the subprocess fail after launch.

The example only illustrates checking for presence. For secrets such as tokens, do not write values into logs, exception messages, the command line, or diagnostic reports. If checks are needed, only log present/absent status or a safe identifier.

## 8. Modifying the Environment Before or After start?

Changes to the map must be made before calling `start()` in order to affect that subprocess.

~~~java
ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

builder.environment().put("APP_MODE", "batch");

Process first = builder.start();

// Thay đổi này chỉ ảnh hưởng các lần start tiếp theo từ builder.
builder.environment().put("APP_MODE", "interactive");

Process second = builder.start();
~~~

`first` was launched with the configuration at the time `start()` was called. Modifying the map afterward does not modify the environment of the already running process. The next `start()` call uses the builder's new configuration.

A `ProcessBuilder` can be used to launch multiple processes with the same configuration or configuration adjusted between calls. However, the builder is not designed for multiple threads to modify and launch concurrently without synchronization. If multiple threads coordinate launches, create a separate builder for each job or guard the entire configuration and start sequence.

## 9. Complete Example: Configuring Environment Variables for a Subprocess

Suppose the parent process needs to launch a data-processing tool and pass the run mode, input directory, and trace flag:

~~~java
import java.io.File;
import java.io.IOException;
import java.util.Map;

public class StartWorker {
    public static void main(String[] args) throws IOException {
        ProcessBuilder builder =
                new ProcessBuilder("worker-tool", "--process");

        Map<String, String> environment = builder.environment();
        environment.put("APP_MODE", "batch");
        environment.put("APP_INPUT_DIR", "data/incoming");
        environment.put("APP_TRACE", "false");

        builder.directory(new File("C:/jobs/current"));

        Process process = builder.start();
    }
}
~~~

The executable name and paths in the example are illustrative. In deployment, use an executable available on the target machine and valid paths for that operating system.

`directory()` sets the subprocess's working directory. The working directory is not an environment variable, though it is often configured at the same time because the subprocess may read relative files from the working directory.

Do not concatenate one large command string expecting `ProcessBuilder` to parse it into executable and arguments automatically. Pass the executable and each argument separately via the constructor or `command(List<String>)`.

## 10. Subprocess Reading Variables via System.getenv()

On the subprocess side, read variables using `System.getenv(name)` just like reading the environment of any JVM:

~~~java
public class WorkerMain {
    public static void main(String[] args) {
        String mode = System.getenv("APP_MODE");
        String inputDir = System.getenv("APP_INPUT_DIR");
        String trace = System.getenv("APP_TRACE");

        if (mode == null) {
            mode = "default";
        }

        System.out.println("mode=" + mode);
        System.out.println("inputDir=" + inputDir);
        System.out.println("trace=" + trace);
    }
}
~~~

If a variable was not passed or was removed from the builder's environment, `System.getenv(name)` in the subprocess may return `null`.

The subprocess only sees the environment provided by the operating system at launch time. It cannot read changes not yet passed from the builder, nor can it modify the parent process's environment in reverse.

## 11. Java-to-Java Example for Testing the Environment

You can launch a child Java class using the same JVM currently running. This creates an example independent of the `env` command on Unix or `set` on Windows.

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.Map;

public class ParentProcess {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        String javaHome = System.getProperty("java.home");
        String executable = javaHome + File.separator
                + "bin" + File.separator + "java";

        String osName = System.getProperty("os.name");
        if (osName.toLowerCase().indexOf("windows") >= 0) {
            executable = executable + ".exe";
        }

        String classPath = System.getProperty("java.class.path");

        ProcessBuilder builder = new ProcessBuilder(
                executable,
                "-cp",
                classPath,
                "ChildProcess");

        Map<String, String> environment = builder.environment();
        environment.put("APP_MODE", "integration-test");
        environment.put("APP_REGION", "ap-southeast");

        builder.redirectErrorStream(true);

        Process process = builder.start();
        BufferedReader reader = new BufferedReader(
                new InputStreamReader(process.getInputStream()));

        try {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        } finally {
            reader.close();
        }

        int exitCode = process.waitFor();
        System.out.println("exitCode=" + exitCode);
    }
}
~~~

Child class:

~~~java
public class ChildProcess {
    public static void main(String[] args) {
        System.out.println("APP_MODE="
                + System.getenv("APP_MODE"));
        System.out.println("APP_REGION="
                + System.getenv("APP_REGION"));
    }
}
~~~

Compile both classes into the same classpath and run `ParentProcess`. The parent process passes two variables; the child process reads them using `System.getenv()`.

The example uses `redirectErrorStream(true)` to merge stderr into stdout so only one stream needs to be read. In a real application, subprocess output must be consumed early enough. If stdout or stderr buffers fill up while the parent waits in `waitFor()`, the subprocess may block when writing and create a deadlock.

## 12. Inherit Everything or Build a Minimal Environment?

By default, ProcessBuilder starts from a copy of the parent process's environment. This is usually the right choice because the subprocess needs PATH, locale, temporary directory, or runtime configuration.

The environment map also allows `clear()` to remove all variables and then add back an allowed list:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("controlled-worker", "--run");

Map<String, String> environment = builder.environment();
environment.clear();

environment.put("APP_MODE", "isolated");
environment.put("APP_INPUT", "input.dat");
~~~

This is a technical illustration, not a safe configuration applicable to every program. Many executables require system variables to launch or operate properly. On Windows, for example, the environment may require system variables like `SystemRoot`; other programs may need PATH, HOME, TEMP, locale, or runtime variables.

If a minimal environment is required, build an allowlist based on the executable's documentation, operating system, and deployment environment. Test on the actual target operating system. Do not clear all variables just to "clean up" without verifying dependencies.

## 13. Variable Names and Differences Across Operating Systems

Environment variable names do not follow identical rules across all operating systems:

- Some systems are case-sensitive.
- Windows typically treats variable names case-insensitively.
- Standard variables and application-specific variables may differ across deployment environments.
- Values are always strings, but path conventions and separators depend on the operating system.

Do not create two variables differing only in capitalization, such as `PATH` and `Path`, expecting them to exist independently on all platforms.

For application-defined variables, choose a consistent naming style, typically uppercase with underscores like `APP_MODE` or `SERVICE_ENDPOINT`. Read the exact same name in both parent and child processes.

Paths in values must also match the operating system. Use `File.separator` to build local paths in Java; do not assemble Windows paths and pass them to a Unix environment or vice versa.

## 14. Value Rules and Errors When Modifying the Environment Map

The map returned by `environment()` is modifiable, but the operating system imposes its own restrictions on environment variable names and values.

Keep in mind:

- Do not pass `null` names or values.
- Do not assume every Java string is accepted by the operating system as an environment name/value.
- Some invalid names or values may cause map operations or `start()` to throw `IllegalArgumentException`.
- Platforms that do not support environment operations may throw `UnsupportedOperationException`.
- Environment values typically have a total size limit; the limit depends on the operating system.

~~~java
ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

Map<String, String> environment = builder.environment();

String value = "batch";
if (value != null) {
    environment.put("APP_MODE", value);
}

environment.remove("APP_OLD_MODE");
~~~

Do not catch every `RuntimeException` and ignore it. Handle configuration errors at the point where it is clear which variable is being set and report the variable name without logging sensitive values.

## 15. Environment Variables Are Not System Properties

Two mechanisms are frequently confused:

~~~java
System.setProperty("app.mode", "test");
String property = System.getProperty("app.mode");

ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

builder.environment().put("APP_MODE", "test");
String variable = builder.environment().get("APP_MODE");
~~~

`System.setProperty()` modifies system properties within the current JVM. `ProcessBuilder.environment().put()` modifies the environment passed to the subprocess.

A system property does not automatically become an environment variable. An environment variable also does not automatically become a system property. If the subprocess needs a value, pass it via the exact channel the subprocess reads.

If the subprocess is also Java, configuration can be passed via `-Dname=value` on the command line to create a system property for the child JVM; or passed via environment and read using `System.getenv()`. Pick one clear convention, avoiding duplicate passing without precedence rules.

## 16. Environment Variables Are Not Automatically Interpolated in Commands

`ProcessBuilder` takes a list of executable and arguments. It does not automatically expand placeholders like `$HOME` or `%APP_MODE%`.

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "some-tool",
        "--output",
        "$APP_OUTPUT");

builder.environment().put("APP_OUTPUT", "result.txt");
~~~

In the example, the final argument remains the literal string `$APP_OUTPUT`. Only a shell has its own interpolation syntax, and syntax differs between Unix and Windows shells.

If a shell is genuinely needed, invoke the shell as a separate executable and pass script/arguments according to that shell's quoting rules. However, concatenating untrusted data into a shell script can create command injection. For normal commands, pass the executable and each argument separately, while passing configuration through the environment map or a config file.

## 17. PATH and Executables Need Careful Handling

The PATH variable is commonly used by the operating system to locate executables when the command is just a short name. You can adjust PATH in the child environment, but how executables are searched and when the OS performs lookup can vary by platform.

For critical executables, specify the full configured or deployment-verified path. Do not depend on a PATH provided by untrusted users.

If you need to prepend or append a directory to PATH, preserve the existing value and use the OS-specific separator. Do not hardcode Unix's `:` or Windows's `;` without checking the platform.

~~~java
String separator = File.pathSeparator;
Map<String, String> environment = builder.environment();

String oldPath = environment.get("PATH");
String extraDirectory = "tools/bin";

if (oldPath == null || oldPath.length() == 0) {
    environment.put("PATH", extraDirectory);
} else {
    environment.put("PATH",
            extraDirectory + separator + oldPath);
}
~~~

This is an illustrative pattern. On Windows, the variable name may appear as `Path` instead of `PATH`; check the map and platform rules before modifying to avoid creating duplicate names or unintended overrides.

## 18. Do Not Put Secrets in Logs or Command Lines

Environment variables are convenient for passing configuration, yet they are not a secret vault. Values can appear in process diagnostic tools, environment dumps, debug logs, wrapper scripts, or be inherited further by child processes.

When passing tokens, passwords, or credentials:

- Do not print the entire `environment()` map to logs.
- Do not concatenate secrets into command strings or exception messages.
- Restrict access permissions on the account running the process and the host machine.
- Only pass variables needed by that specific subprocess.
- Remove variables from the builder when no longer needed for subsequent launches, if the builder is reused.
- Prefer a dedicated secret mechanism or files/pipes with restricted permissions when high security is required.

Removing a variable from the builder does not revoke the value the subprocess already received, does not erase copies the subprocess already read, and does not guarantee erasure from memory. Therefore, do not treat `remove()` as secret revocation.

## 19. Do Not Share a Mutable ProcessBuilder Across Threads

`ProcessBuilder` and its environment map are not automatically synchronized. If two threads concurrently modify variables or call `start()` on one builder, configurations can interleave unexpectedly.

A manageable pattern is creating a separate builder for each run:

~~~java
public Process startWorker(String mode)
        throws IOException {

    ProcessBuilder builder =
            new ProcessBuilder("worker-tool", "--run");

    builder.environment().put("APP_MODE", mode);

    return builder.start();
}
~~~

Each call creates an independent builder. If a shared builder must be reused, synchronize the entire configuration and `start()` block, not just individual `put()` calls.

Do not confuse a map being modifiable with the map being safe for concurrent access.

## 20. Error Handling and Process Lifecycle

`start()` can fail if the executable does not exist, cannot be executed, the working directory is invalid, or the environment configuration is rejected by the operating system. This method throws `IOException` for launch errors and may throw runtime exceptions for invalid configuration.

After a successful start, the process has its own lifecycle:

- Read stdout/stderr if results or diagnostics are needed.
- Close streams after finishing reading.
- Call `waitFor()` when waiting for the process to finish.
- Check the exit code to determine success according to the executable's contract.
- If work is cancelled, use an appropriate process termination mechanism and release resources.

Do not call `waitFor()` before handling output if the subprocess may write large amounts of data to pipes. Pipe buffers are limited; if full, the subprocess blocks on write while the parent process is waiting for it to finish.

The Java-to-Java example above merges stderr into stdout and reads to EOF before calling waitFor. For applications with large output or needing two separate streams, both stdout and stderr must be consumed concurrently by separate reader threads.

## 21. Testing Subprocess Environment

A test should verify the result observed from the subprocess, not only inspect the map inside the builder.

Cases to cover:

1. Newly added variables appear in the subprocess's `System.getenv()`.
2. Existing variables are overridden with the expected values.
3. Removed variables are absent from the child environment, if no other source re-adds them.
4. Non-existent variables are handled as `null`.
5. Empty values are distinguished from absent variables.
6. The default environment still retains essential system variables.
7. Variable names work properly on Windows and Unix-like systems.
8. Paths and PATH use the correct platform separator.
9. The subprocess receives correct values even when a builder is reused.
10. Executable or working directory errors are reported clearly.
11. Large output does not deadlock parent/child processes.
12. Secrets do not appear in test logs or error reports.

Integration tests should run on the operating systems supported by the product. Environments of CI runners, service accounts, and interactive shells can differ; do not assume a local machine represents production.

## 22. Common Mistakes

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Using `System.getenv()` to modify parent environment | Map is unmodifiable | Modify `ProcessBuilder.environment()` before start |
| Confusing environment variables with system properties | Subprocess cannot read expected configuration | Standardize transmission channel and reading API |
| Modifying map after `start()` expecting running child to update | Current process does not receive updates | Configure before each start |
| Thinking ProcessBuilder interpolates `$VAR` or `%VAR%` automatically | Arguments keep literal placeholders | Use variable-reading API in child or explicit shell |
| Clearing the entire environment without checking | Executable or runtime may fail to run | Use allowlist and keep required system variables |
| Overwriting PATH with a single directory | Executables/dependencies cannot be found | Preserve old value and use platform separator |
| Assuming identical variable casing across OSes | Configuration differs across operating systems | Standardize names and test on target OS |
| Printing entire environment to logs | Exposes tokens or sensitive info | Only log variable names/status |
| Passing secrets then thinking remove revokes them | Child already received or copied the secret | Limit scope and use appropriate secret mechanism |
| Sharing a builder across multiple threads | Configurations interleave | Dedicated builder or synchronization |
| Waiting for waitFor before reading pipes | Deadlock when buffer fills | Consume stdout/stderr beforehand or concurrently |
| Only inspecting parent's map | Misses failures passing to child | Integration test by reading System.getenv in child |

## 23. Hands-on Exercise

A Java application needs to launch a subprocess to generate reports. The subprocess requires three variables `APP_MODE`, `APP_OUTPUT_DIR`, and `APP_TRACE`. It also inherits an `APP_DEBUG` variable from the parent environment, which must not be enabled when running in production.

**Questions:**

1. Which API retrieves ProcessBuilder's environment map?
2. How do you add `APP_MODE=production`?
3. How do you add the output directory and trace flag?
4. How do you remove `APP_DEBUG` from the child environment?
5. Why does `System.getenv()` in the parent process not change after these operations?
6. Which API does the subprocess use to read `APP_MODE`?
7. If you call `start()` and then change `APP_MODE`, will the already running process receive the new value?
8. Why should you not call `environment().clear()` without preserving system variables?
9. How do you prepend a directory to PATH in a platform-appropriate way?
10. Why should you not write the entire environment map to logs?
11. Does `ProcessBuilder` automatically substitute `$APP_OUTPUT_DIR` in command arguments?
12. Why must output be read before or concurrently with waiting for the process to finish?

### Suggested Answers

1. `builder.environment()`.
2. `builder.environment().put("APP_MODE", "production")`.
3. Use `put()` with string values following the agreed convention.
4. Call `builder.environment().remove("APP_DEBUG")`.
5. The builder's map is configuration specific to the subprocess; Java does not modify the parent process's environment.
6. `System.getenv("APP_MODE")`.
7. No. Changes only apply to subsequent starts.
8. The subprocess may need PATH, SystemRoot, HOME, TEMP, or runtime variables.
9. Use `File.pathSeparator`, preserve the old PATH value, and check variable naming conventions on the OS.
10. The map may contain tokens, passwords, or sensitive data.
11. No. ProcessBuilder passes arguments verbatim; only a shell has its own interpolation mechanism.
12. Pipes have limited buffers; the child may block on write if the parent waits without reading.

## 24. Pre-Launch Checklist for Subprocesses

Before calling `start()`, verify:

1. **Command:** are executable and each argument separated?
2. **Environment source:** does the builder inherit the right environment from the parent process?
3. **Required variables:** are required variables present and non-empty?
4. **Overrides:** have overridden variables been set before start?
5. **Removal:** have unwanted variables been removed under the exact names?
6. **Parent isolation:** is it understood that changes only affect the child environment?
7. **Platform:** are variable names, PATH separator, and paths appropriate for the OS?
8. **Minimum environment:** if clearing the map, have essential system variables been retained?
9. **Secrets:** are logging and unnecessary secret propagation avoided?
10. **Shell:** are shell interpolation and command concatenation from untrusted data avoided?
11. **Concurrency:** is a mutable builder shared across threads?
12. **Output:** are stdout/stderr consumed to avoid deadlocks?
13. **Failure:** are IOException, misconfiguration, and exit codes handled?
14. **Tests:** have variables been verified to actually appear in the subprocess on the target OS?

`ProcessBuilder.environment()` provides a modifiable map to configure the environment for subprocesses. Read and set variables before `start()`, distinguish the child environment from the parent process's `System.getenv()`, and test variable naming/path differences across operating systems. The environment is a useful configuration channel, not a secret vault; restrict passed variables, avoid logging secrets, and manage the process lifecycle and streams carefully. This remains practical in modern Java.
