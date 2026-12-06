# System.getenv and the Current Process Environment

## 1. Role of Environment Variables in Java Applications

An *environment variable* is a string name-value pair provided to a process by the operating system. They are commonly used to pass startup configuration such as listening ports, run modes, paths, service endpoints, and connection details.

Java provides two ways to read the environment of the current process via the `java.lang.System` class:

- `System.getenv(String name)` reads the value of a single variable by name.
- `System.getenv()` returns a map containing the environment variables visible to the Java process.

These APIs have been part of the Java platform since Java 5 and are still used in modern JDKs. This lesson focuses on how to read, validate, and feed environment configuration into an application in a controlled way.

In the `JAVA_VERSION_JAVA5` module, this content connects Java 5 fundamentals with modern application operations. We need to clearly distinguish the running JVM's environment from an environment configured specifically for a subprocess.

After this lesson, you will be able to:

1. Read an environment variable using `System.getenv(name)`.
2. Iterate over the environment map using `System.getenv()`.
3. Distinguish an absent variable from a variable with an empty value.
4. Understand that the environment map is read-only and cannot be used to modify the JVM's environment.
5. Distinguish environment variables from Java system properties.
6. Parse, validate, and structure configuration according to business data types.
7. Protect sensitive information and write tests independent of the developer machine's environment.
8. Use `ProcessBuilder.environment()` when configuring a subprocess's environment.

## 2. Reading a Variable with System.getenv(String)

The simplest usage is passing the name of the variable to read:

```java
public class EnvironmentDemo {
    public static void main(String[] args) {
        String path = System.getenv("PATH");

        if (path == null) {
            System.out.println("PATH is not defined");
        } else {
            System.out.println("PATH is available");
        }
    }
}
```

`System.getenv("PATH")` returns the value as a `String` if the variable exists. If no variable with that name exists in the process environment, the method returns `null`.

You should not print the entire `PATH` value merely to verify the variable exists. Paths can reveal machine structure or deployment details. In real examples, read only the specific variables the feature needs.

Some common variables:

| Variable name | Common purpose |
| --- | --- |
| `PATH` | List of directories where the OS searches for executables |
| `HOME` | Home directory on many Unix-like systems |
| `USER` | Account name on many Unix-like systems |
| `TEMP` / `TMP` | Temporary directory on some operating systems |
| `JAVA_HOME` | JDK/JRE installation path by deployment convention |
| `APP_PORT` | Example of an application-defined configuration variable |
| `APP_DATABASE_URL` | Example of an application-defined database connection endpoint |

Not every operating system provides the same set of variables. Applications should define their own configuration variable names and document them rather than assuming every machine has a specific variable.

## 3. Distinguishing Absent Variables from Empty Values

The following two situations differ:

- Variable does not exist: `System.getenv(name)` returns `null`.
- Variable exists but has an empty string value: the method returns `""`.

Example:

```java
String mode = System.getenv("APP_MODE");

if (mode == null) {
    System.out.println("APP_MODE is missing");
} else if (mode.length() == 0) {
    System.out.println("APP_MODE is present but empty");
} else {
    System.out.println("APP_MODE is configured");
}
```

The application must decide a policy for empty values. For optional variables, an empty string may be treated as unconfigured; for required variables, report a configuration error. Do not accidentally turn an empty value into a valid value if the domain does not permit it.

If you need to distinguish the two states accurately, compare against `null` before calling `trim()` or other methods on the string.

## 4. Reading the Entire Environment with System.getenv()

`System.getenv()` returns a `Map<String, String>` containing the names and values of environment variables visible to the current process:

```java
import java.util.Map;

public class EnvironmentMapDemo {
    public static void main(String[] args) {
        Map<String, String> environment = System.getenv();

        String appMode = environment.get("APP_MODE");
        boolean configured = environment.containsKey("APP_MODE");

        System.out.println("APP_MODE configured: " + configured);
        System.out.println("APP_MODE available: " + (appMode != null));
    }
}
```

This map is useful when checking several keys or passing environment data into a configuration reader component. However, normal applications should read needed variables by name rather than depending on the entire environment.

### 4.1. The Environment Map Is Unmodifiable

The map returned by `System.getenv()` is a read-only map (*unmodifiable map*). Operations such as `put()`, `remove()`, or `clear()` cannot be used to change the current process's environment and will be rejected with `UnsupportedOperationException`.

The following example is invalid:

```java
Map<String, String> environment = System.getenv();

// Không được phép thay đổi map môi trường của JVM.
environment.put("APP_MODE", "production");
```

If a temporary map is needed for computation or testing, create a copy:

```java
Map<String, String> copy =
        new java.util.HashMap<String, String>(System.getenv());

copy.put("APP_MODE", "test");
```

Modifying `copy` only affects an independent map in Java memory. It does not modify environment variables of the current process and does not update the operating system environment.

## 5. Environment Inherited by the Process at Launch

Typically, when a shell, service manager, container runtime, or parent process creates a Java process, it provides a set of environment variables to the new process. The JVM reads that process's environment via `System.getenv()`.

Example in a shell:

```bash
APP_MODE=production APP_PORT=8080 java -jar application.jar
```

The Java application can read:

```java
String mode = System.getenv("APP_MODE");
String port = System.getenv("APP_PORT");
```

On Windows PowerShell, you can configure the environment for processes launched from the shell session:

```powershell
$env:APP_MODE = "production"
$env:APP_PORT = "8080"
java -jar application.jar
```

Configuration syntax depends on the shell and operating system. Once a Java process is running, changing variables in another shell window is not a reliable mechanism to update configuration for the current JVM. Treat environment variables as startup input configuration unless the application has its own reload mechanism.

### 5.1. Each Process Has Its Own Environment

A subprocess may receive an inherited environment or an environment configured specifically by the caller. Two processes running on the same machine can see different values for the same variable name.

Therefore:

- Do not assume all application instances have identical configurations.
- Do not assume the parent process's environment changes automatically when a subprocess modifies its own environment.
- Do not use environment variables as a shared data store with synchronization semantics.
- If configuration needs to change while the application is running, design a suitable reload mechanism or configuration service.

## 6. Variable Names and Differences Between Operating Systems

Variable name matching rules depend on the operating system:

- On many Unix-like systems, variable names are case-sensitive. `APP_MODE` and `app_mode` can be two distinct names.
- On Windows, environment variable names are typically treated case-insensitively.
- Available variables and naming conventions also differ across deployment environments.

To reduce cross-platform errors:

1. Choose a consistent naming convention, usually uppercase with underscores such as `APP_MODE`.
2. Use the exact same spelling in code, deployment documentation, and pipelines.
3. Avoid declaring two variables simultaneously that differ only in capitalization.
4. Do not assume Linux-specific variables exist on Windows or vice versa.
5. Verify configuration in the real deployment environment.

Do not write logic that arbitrarily converts casing for all variable names. Normalization must be part of the configuration contract and align with operating system rules.

## 7. Environment Variables Differ from Java System Properties

Environment variables and Java system properties are two different configuration sources:

| Criterion | Environment variable | Java system property |
| --- | --- | --- |
| Reading API | `System.getenv(name)` | `System.getProperty(name)` |
| Common source | Operating system, shell, container, service manager | JVM argument `-Dname=value` or Java code |
| Typical naming | `APP_PORT` | `app.port` |
| Changing from Java | Current map is read-only; no standard API to modify JVM env | Can use `System.setProperty()` inside the JVM |
| Scope | Process and subprocesses passed the environment | Current JVM, unless the application explicitly forwards it |

Example:

```bash
APP_MODE=production java -Dapp.trace=false -jar application.jar
```

Reading both values in Java:

```java
String mode = System.getenv("APP_MODE");
String trace = System.getProperty("app.trace");
```

Do not use `System.getenv("app.trace")` to read a property passed via `-Dapp.trace`. Likewise, `System.getProperty("APP_MODE")` does not automatically read an environment variable of the same name.

Choose one source according to the application's configuration contract and document clearly how deployments supply the value.

## 8. No Standard API to Modify the Running JVM's Environment

`System.getenv()` only provides an unmodifiable map; `System.getenv(name)` only reads values. Java SE does not provide a standard API to set, delete, or change environment variables of the current JVM process after it has launched.

This is an important distinction between the process environment and system properties:

- `System.setProperty()` modifies system properties inside the JVM.
- Writing to a copy `new HashMap<String, String>(System.getenv())` only modifies the copy.
- Modifying the map returned by `System.getenv()` is rejected.
- `ProcessBuilder.environment()` configures the environment for subprocesses created by that builder.

Do not rely on reflection, mutating internal JDK fields, or implementation-dependent tricks to modify the current process's environment. Those approaches are not a stable Java SE contract and break easily when changing JDKs or operating systems.

If the application needs runtime configuration updates, use a replaceable configuration object, a reloadable configuration file, a protected management API, or a configuration service.

## 9. Parsing and Validating Environment Values

All environment values are strings. The application must convert them to appropriate data types and validate value ranges before use.

Port reading example:

```java
public static int readPort() {
    String raw = System.getenv("APP_PORT");

    if (raw == null) {
        return 8080; // Giá trị mặc định khi biến không tồn tại.
    }

    final int port;
    try {
        port = Integer.parseInt(raw.trim());
    } catch (NumberFormatException ex) {
        throw new IllegalStateException(
                "APP_PORT must be an integer", ex);
    }

    if (port < 1 || port > 65535) {
        throw new IllegalStateException(
                "APP_PORT must be between 1 and 65535");
    }

    return port;
}
```

This example chooses a policy: an absent variable uses the default port; a variable that is present yet empty or non-numeric is a configuration error. That handling avoids silently ignoring an invalid value supplied by deployment.

### 9.1. Validating Booleans Explicitly

`Boolean.parseBoolean(value)` returns `true` if the string equals `true` case-insensitively; any other value, including misspelled strings, yields `false`. That can hide configuration mistakes.

If only two values are accepted, validate explicitly:

```java
public static boolean parseBooleanSetting(String value) {
    if ("true".equalsIgnoreCase(value)) {
        return true;
    }
    if ("false".equalsIgnoreCase(value)) {
        return false;
    }

    throw new IllegalArgumentException(
            "Expected true or false");
}
```

If the variable can be absent, handle `null` before calling the parse function. Choose defaults intentionally and document them in configuration docs.

## 10. Organizing Configuration at Startup

You should not scatter `System.getenv()` calls across many business classes. Read configuration at the composition root or startup phase, parse it into strongly typed structures, and pass required dependencies to components.

Example:

```java
import java.util.Map;

public final class AppConfig {
    private final int port;
    private final String databaseUrl;

    private AppConfig(int port, String databaseUrl) {
        this.port = port;
        this.databaseUrl = databaseUrl;
    }

    public static AppConfig fromEnvironment(
            Map<String, String> environment) {
        String rawPort = environment.get("APP_PORT");
        int port = 8080;

        if (rawPort != null) {
            try {
                port = Integer.parseInt(rawPort.trim());
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException(
                        "APP_PORT must be an integer", ex);
            }
        }

        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                    "APP_PORT is outside the valid range");
        }

        String databaseUrl = environment.get("APP_DATABASE_URL");
        if (databaseUrl == null || databaseUrl.trim().length() == 0) {
            throw new IllegalArgumentException(
                    "APP_DATABASE_URL is required");
        }

        return new AppConfig(port, databaseUrl);
    }

    public int getPort() {
        return port;
    }

    public String getDatabaseUrl() {
        return databaseUrl;
    }
}
```

At startup:

```java
AppConfig config = AppConfig.fromEnvironment(System.getenv());

Application application = new Application(config);
application.start();
```

This organization has the following benefits:

- Environment reading is centralized in one place.
- String values are parsed and validated before the server starts serving.
- Business classes receive strongly typed configuration.
- Tests can provide a mock map.
- Defaults, required values, and error messages can be controlled consistently.

If the application uses a configuration framework, leverage the framework's binding and validation mechanisms rather than building a competing environment-reading layer.

## 11. Precedence Between Configuration Sources

An application may receive configuration from command-line parameters, environment variables, configuration files, system properties, or default values. Java does not mandate a universal precedence order across these sources; the application must define its own contract.

An example policy:

| Order | Source | Role |
| ---: | --- | --- |
| 1 | Command-line parameters | Explicit override for a single run |
| 2 | Environment variable | Configuration provided by the deployment environment |
| 3 | Configuration file | Deployment or application-level values |
| 4 | Code defaults | Safe fallback values |

This is only a design choice, not a JVM rule. An application can choose a different order, as long as it is consistent, documented, and tested.

Do not let two sources set the same property without defining which wins. When debugging, you can log the configuration source name and configured status; avoid logging secret values.

## 12. Protecting Sensitive Data in the Environment

Environment variables are frequently used to pass credentials, tokens, or connection strings. They are convenient for deployment, yet they are not a vault with absolute guarantees.

Some risks:

- Subprocesses may inherit environment variables they do not need.
- Values can appear in diagnostic dumps, crash reports, debug logs, or process inspection tools depending on the platform.
- Users with process inspection or machine admin rights can read part of the environment.
- Printing all of `System.getenv()` can expose tokens and passwords.
- Values may be stored in scripts, pipeline logs, or deployment configs.

Good practices:

1. Only read variables the application actually needs.
2. Do not log the entire environment map.
3. Do not include secrets in exception messages or startup logs.
4. Restrict read permissions and secret lifetime according to the deployment platform.
5. Prefer a secret manager or dedicated credential issuance mechanism when high security is required.
6. Do not pass secrets to a subprocess if that subprocess does not need them.
7. Maintain processes for rotation, revocation, and handling secret exposure.

When reporting errors, only state the variable name or violated rule; do not print sensitive input values.

## 13. Configuring Subprocess Environments with ProcessBuilder

`System.getenv()` reads the environment of the current Java process. When needing to launch another process with dedicated variables, use `ProcessBuilder.environment()`.

Example:

```java
import java.io.IOException;
import java.util.Map;

public class ChildProcessDemo {
    public static void main(String[] args) throws IOException {
        ProcessBuilder builder =
                new ProcessBuilder("tool", "--version");

        Map<String, String> childEnvironment =
                builder.environment();

        childEnvironment.put("APP_MODE", "batch");
        childEnvironment.remove("APP_DEBUG");

        Process child = builder.start();
    }
}
```

Each `ProcessBuilder` has an environment map used to configure the process to be created. This map is initially populated from the current environment; modifying it affects the subprocess started from that builder.

Distinction:

| Operation | Scope of effect |
| --- | --- |
| `System.getenv("APP_MODE")` | Reads variable of the current JVM |
| `System.getenv()` | Reads environment map of the current JVM |
| `builder.environment().put(...)` | Sets variable for the subprocess |
| `builder.environment().remove(...)` | Removes variable from the subprocess environment |
| `System.setProperty(...)` | Modifies Java system property in the JVM |

### 13.1. Do Not Arbitrarily Clear the Entire Subprocess Environment

You can call `builder.environment().clear()` to start from an empty environment and then add needed variables, but some programs or operating systems require platform variables such as executable search paths or system info.

Only use an allowlist environment once you have fully identified the minimum variables the subprocess requires. If you only need to change a few variables, keep the inherited environment and use `put()` or `remove()` for specific keys.

Do not use `put(name, null)` to remove a variable; use `remove(name)`.

### 13.2. Modifying the Child Environment Does Not Modify System.getenv()

After modifying `builder.environment()`, calling `System.getenv("APP_MODE")` in the current JVM still returns the JVM's environment value. The new value is only placed into the subprocess's environment when the builder launches that process.

`ProcessBuilder` also passes the command argument list element by element; it does not automatically open a shell to expand variable syntax such as `$HOME` or `%USERPROFILE%`. If shell expansion is needed, invoke the shell explicitly and handle inputs carefully to prevent command injection.

## 14. Testing Environment Configuration

You should not write tests that depend on the real environment variables of a developer or CI machine. Java SE has no standard API to modify the current JVM's environment, and using reflection to mutate internal maps is not a stable testing approach.

Design parsing functions to accept `Map<String, String>` like the `AppConfig.fromEnvironment` example above. In production pass `System.getenv()`; in tests pass a test-created map.

Example:

```java
import java.util.HashMap;
import java.util.Map;

public class AppConfigTestExample {
    public static void main(String[] args) {
        Map<String, String> environment =
                new HashMap<String, String>();

        environment.put("APP_PORT", "9090");
        environment.put(
                "APP_DATABASE_URL",
                "jdbc:example://localhost/app");

        AppConfig config =
                AppConfig.fromEnvironment(environment);

        if (config.getPort() != 9090) {
            throw new AssertionError("Unexpected port");
        }
    }
}
```

Tests should cover:

- Missing required variables.
- Missing optional variables and defaults applied.
- Empty or whitespace-only values.
- Invalid numbers, negative numbers, or out-of-range values.
- Booleans with values outside `true`/`false`.
- Variable names with correct and incorrect casing per application contract.
- Secrets not appearing in logs or error messages.
- Subprocess configuration verified via `ProcessBuilder`'s map when needed.

If you want to integration-test providing env before the JVM starts, configure the environment in the process runner or CI job and run tests in a new process. Do not modify the machine's global environment to serve a unit test.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming a variable always exists | NullPointerException or missing config | Check `null` and define default/required rules |
| Treating empty string identically to missing variable | Ignores invalid config | Handle missing and empty separately |
| Calling `put()` on `System.getenv()` | UnsupportedOperationException | Create a copy if a local map is needed |
| Thinking modifying a map copy changes JVM environment | Process still receives old values | Use app configuration or ProcessBuilder for child |
| Confusing environment variables with system properties | Reads wrong config source | Use the right API and document the source |
| Assuming variable casing rules are always the same | Bugs when running cross-platform | Consistent naming convention and test on target OS |
| Using Boolean.parseBoolean for strict validation | Invalid values get treated as false | Explicitly accept true/false and reject others |
| Reading env everywhere in code | Hard to test and control configuration | Parse once and inject config |
| Printing the entire environment map | Secret leaks | Only log key names or status |
| Letting child processes inherit all secrets | Expands data exposure scope | Limit variables passed to child |
| Using reflection to mutate env map | Implementation/JDK dependent | Inject map into parser or configure before start |
| Treating env as a runtime reload mechanism | Configuration does not change as expected | Use a dedicated reload mechanism/config service |
| Invoking shell with untrusted data | Command injection risk | Use separated command and arguments, avoid shell if unnecessary |

## 16. Self-Assessment Exercises

### Exercise 1. Reading a Variable

Which method reads the value of the `APP_MODE` environment variable?

**Answer:** `System.getenv("APP_MODE")`.

### Exercise 2. Return Value

If the variable does not exist, what does `System.getenv(name)` return?

**Answer:** Returns `null`. If the variable exists with an empty value, the result is an empty string.

### Exercise 3. Read-Only Map

Why is `System.getenv().put("APP_MODE", "test")` invalid?

**Answer:** The map returned by the API is unmodifiable; it only allows reading the current environment, not modifying the process's environment.

### Exercise 4. System Property

An application is launched with `-Dapp.port=8080`. Which API should be used to read it?

**Answer:** `System.getProperty("app.port")`. This is a Java system property, not an environment variable.

### Exercise 5. Modifying Current Env

Can Java SE be used to set `APP_MODE` for the JVM itself after the JVM has started?

**Answer:** There is no standard API to modify environment variables of the current process. You can modify system properties or use a dedicated runtime configuration mechanism.

### Exercise 6. Child Process

To have a subprocess receive `APP_MODE=batch`, which API do you use?

**Answer:** Create a `ProcessBuilder`, get `builder.environment()`, and call `put("APP_MODE", "batch")` before `start()`.

### Exercise 7. Testing

How can you test a configuration parser without depending on the machine's real env?

**Answer:** Have the parser accept `Map<String, String>`; production passes `System.getenv()`, while tests pass a mock `HashMap`.

### Exercise 8. Security

Why should you not log the entire output of `System.getenv()`?

**Answer:** The map may contain tokens, passwords, internal endpoints, or sensitive deployment data. Only log configuration status or necessary variable names.

## 17. Deployment Checklist

1. Are variable names documented and used consistently?
2. Are missing variables distinguished from empty values?
3. Are values parsed and validated before the application starts serving?
4. Are defaults chosen explicitly and suited to business logic?
5. Are environment variables distinguished from Java system properties?
6. Is configuration read at startup and injected into consuming components?
7. Are dependencies on OS-specific variables avoided?
8. Is printing the entire environment map or secrets avoided?
9. Are environment variables passed to subprocesses restricted?
10. Is `ProcessBuilder.environment()` used for its intended purpose?
11. Is reflection to modify the current JVM's env avoided?
12. Do unit tests use mock maps and check edge cases?
13. Does the configuration contract define precedence between CLI, env, file, and defaults?
14. Is there a dedicated mechanism if runtime configuration reloading is required?

## 18. References

- [Java SE 26 API — System.getenv()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#getenv()): API for reading the current process's environment map and the unmodifiable map contract.
- [Java SE 26 API — System.getenv(String)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#getenv(java.lang.String)): API for reading a variable by name.
- [Java SE 26 API — System Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#getProperty(java.lang.String)): API for reading Java system properties, a configuration source distinct from environment variables.
- [Java SE 26 API — ProcessBuilder.environment()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html#environment()): environment map configured for subprocesses.

**Key Takeaway:** `System.getenv(name)` reads a single variable; `System.getenv()` returns the read-only environment map of the current JVM. Environment values are strings requiring parsing and validation; do not treat them as Java system properties or an absolute secret vault. When launching subprocesses, configure them separately via `ProcessBuilder.environment()`.
