# System Properties, Environment Variables, and Configuration Scope Differences

Java applications commonly receive configuration from many sources: code defaults, JVM arguments, system properties, environment variables, command-line arguments, and configuration files. These sources have similar syntax, yet their scopes and lifecycles differ. Confusing them can cause a setting to take effect only in the current JVM, fail to propagate to child processes, or be read too early before the application updates its value.

A **system property** is a string key-value pair belonging to a single process's Java runtime. Applications read and can update them with `System.getProperty()` and `System.setProperty()`. An **environment variable** is a variable provided to the process by the operating system at launch; Java reads them via `System.getenv()`. Standard Java APIs provide no way to modify the current process's environment.

Both configuration types may hold information such as a profile name or endpoint, yet they do not automatically convert into one another:

- `-Dapp.mode=prod` creates a system property for the launched JVM.
- `APP_MODE=prod` sets an environment variable for the process using shell/OS syntax.
- `System.setProperty("app.mode", "prod")` modifies a system property in the current JVM.
- `ProcessBuilder.environment().put("APP_MODE", "prod")` sets an environment variable for the child process created by ProcessBuilder.

This lesson explains the scope of each source, how configuration is passed at launch and at runtime, how child processes inherit the environment, configuration precedence rules, and common mistakes when deploying Java services.

## 1. Distinguishing Configuration Sources

| Source | How Provided | Primary Scope | Mutable at Runtime? |
|---|---|---|---|
| System property | `-Dname=value`, `System.setProperty` | Current process's Java runtime | Yes, via API in the current JVM |
| Environment variable | Shell, OS, container runtime, orchestrator | Process environment and inherited by child processes | Standard Java API cannot modify current environment |
| JVM option | `-X...`, `-XX:...` | JVM configuration at startup or runtime depending on option | Mostly must be set at startup |
| Application argument | `java App arg1`, `java -jar app.jar arg1` | Received by application via `main(String[] args)` | Interpreted by application |
| File/config service | File, mounted secret/config, remote config | Application-defined scope | Reloadable if supported by application |
| Java runtime API | `Runtime`, `System`, management APIs | Process/JVM or specific object | Depends on API |

The label "configuration" does not determine scope. What matters is who creates the value, which process receives it, and which API reads it.

## 2. What is a System Property?

A system property is a `String` name-value pair stored in the Java runtime's property set. The JVM and standard libraries use several properties to expose runtime details, locale, encoding, paths, user directory, and other settings.

~~~java
String mode = System.getProperty("app.mode");
String userHome = System.getProperty("user.home");
String javaVersion = System.getProperty("java.version");
~~~

Reading with a default value:

~~~java
String mode = System.getProperty("app.mode", "dev");
~~~

If the key does not exist, the overload with a default value returns the default. The single-parameter overload returns `null` when the key does not exist.

### 2.1. Setting properties with -D

The Java launcher allows setting system properties via the `-D` option:

~~~bash
java -Dapp.mode=prod -Dapp.port=8080 -jar service.jar
~~~

When the JVM starts, these properties are placed into system properties. Code can read:

~~~java
String mode = System.getProperty("app.mode");
int port = Integer.parseInt(System.getProperty("app.port", "8080"));
~~~

Argument placement matters greatly. JVM options must precede the main class name or `-jar`:

~~~bash
# Correct: app.mode is a system property
java -Dapp.mode=prod -jar service.jar

# Wrong if intended as a JVM property:
java -jar service.jar -Dapp.mode=prod
~~~

In the second command, `-Dapp.mode=prod` is passed to the application as an application argument; the JVM launcher has already finished accepting JVM options before `-jar`.

### 2.2. Setting properties in code

~~~java
System.setProperty("app.mode", "test");
String mode = System.getProperty("app.mode");
~~~

`System.setProperty()` updates a system property in the current JVM. Other components in the same JVM can read the new value if they query the property afterward.

Clearing a property:

~~~java
System.clearProperty("app.mode");
~~~

After clearing, `System.getProperty("app.mode")` returns `null` unless a default is supplied at the read site.

Do not use system properties as a mutable configuration store for every request. They are JVM-wide global state; changing a property can affect other libraries and cause hard-to-reason-about behavior when multiple threads read and write concurrently.

## 3. Reading and Updating the System Properties Set

`System.getProperties()` returns a `Properties` object containing the system properties:

~~~java
Properties properties = System.getProperties();
properties.list(System.out);
~~~

Key APIs:

| API | Purpose |
|---|---|
| `System.getProperty(key)` | Reads a property |
| `System.getProperty(key, defaultValue)` | Reads with a default |
| `System.setProperty(key, value)` | Sets or updates a property |
| `System.clearProperty(key)` | Removes a property |
| `System.getProperties()` | Gets the system properties set |
| `System.setProperties(properties)` | Replaces the runtime's system properties set |

`System.setProperties()` has broad impact. Replacing the entire property set can drop properties relied upon by the JVM or libraries. In typical applications, prefer updating a specific key via `setProperty` or using application-specific configuration instead of replacing the entire set.

### 3.1. System properties are strings

Return values are `String`; the application must parse and validate them:

~~~java
int poolSize = Integer.parseInt(
    System.getProperty("app.pool.size", "16")
);
~~~

If the value is invalid, `Integer.parseInt` throws `NumberFormatException`. For production configuration, validate ranges and clearly report the offending key:

~~~java
static int readPositiveInt(String key, int defaultValue) {
    String raw = System.getProperty(key);
    if (raw == null) {
        return defaultValue;
    }

    final int value;
    try {
        value = Integer.parseInt(raw);
    } catch (NumberFormatException e) {
        throw new IllegalArgumentException(
            "System property " + key + " must be an integer", e
        );
    }

    if (value <= 0) {
        throw new IllegalArgumentException(
            "System property " + key + " must be positive"
        );
    }
    return value;
}
~~~

Do not silently fall back to defaults for every invalid production value if doing so causes the service to run with an unintended configuration.

### 3.2. Boolean properties

~~~java
boolean enabled = Boolean.parseBoolean(
    System.getProperty("app.feature.enabled", "false")
);
~~~

`Boolean.parseBoolean` returns true if the string equals `"true"` case-insensitively; any other value, including typos, becomes false. If invalid configuration must be detected, validate explicitly instead of blindly using this parser.

Java also has `Boolean.getBoolean(name)`, which reads the system property named by the argument and then parses its value. It does not parse the `name` string itself as a boolean.

## 4. What is an Environment Variable?

An environment variable is a name-value pair provided by the process environment. Shells, service managers, container runtimes, or orchestrators can set them before launching Java.

Example in a POSIX shell:

~~~bash
APP_MODE=prod APP_PORT=8080 java -jar service.jar
~~~

Or:

~~~bash
export APP_MODE=prod
export APP_PORT=8080
java -jar service.jar
~~~

In PowerShell:

~~~powershell
$env:APP_MODE = "prod"
$env:APP_PORT = "8080"
java -jar service.jar
~~~

Reading environment in Java:

~~~java
String mode = System.getenv("APP_MODE");
String portText = System.getenv("APP_PORT");
~~~

Reading with a default:

~~~java
String mode = System.getenv().getOrDefault("APP_MODE", "dev");
~~~

`System.getenv()` does not return system properties. It returns the process's environment map.

## 5. Differences in Scope and Mutability

System properties and environment variables have different lifecycles:

| Question | System property | Environment variable |
|---|---|---|
| Where created? | JVM launcher, JVM, or Java application | OS/process launcher/container runtime |
| Read with which API? | `System.getProperty` | `System.getenv` |
| Standard Java setter? | Yes, `System.setProperty` | No standard setter for current process environment |
| Mutable in a running JVM? | Yes, but affects only the current JVM and code re-reading the value | Not via standard Java API |
| Child processes receive values? | Not automatically | Typically inherit environment at process creation time |
| Other processes see changes? | No | Do not automatically see parent changes after launch |
| Data types | String/String | String/String |

### 5.1. System properties are not machine-wide configuration

Suppose there are two Java processes:

~~~text
Process A: java -Dapp.mode=prod -jar service-a.jar
Process B: java -Dapp.mode=test -jar service-b.jar
~~~

The two JVMs have separate sets of system properties. Modifying `app.mode` in Process A does not update Process B. Even if two applications run inside the same container or on the same host, system properties remain scoped to each process/JVM.

### 5.2. Environment is inherited at process creation

When a process is created, it receives its environment from the parent process according to OS/process launcher rules. Changing the shell's environment after a process has started does not update the running process's environment snapshot.

~~~text
Shell sets APP_MODE=prod
   |
   +--> Java process A receives APP_MODE=prod
   |
   +--> Java process B receives APP_MODE=prod
~~~

If the shell changes `APP_MODE` to `test` after Process A has started, Process A still sees the environment it received at launch. Process B launched afterward can receive the new value.

### 5.3. Java has no System.setenv()

Java SE provides no standard API to modify the current process's environment. Do not use reflection or access internal JDK classes to mutate the environment map; that approach is implementation-dependent, may be blocked by module encapsulation, and is not part of the API contract.

If an application needs runtime configuration changes, use application configuration, file reloading, a config service, or system properties with clear synchronization rules.

## 6. ProcessBuilder and Child Process Environment

Java can set the environment for a **child process** via `ProcessBuilder.environment()`.

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java", "-jar", "worker.jar"
);

Map<String, String> childEnv = builder.environment();
childEnv.put("APP_MODE", "batch");
childEnv.put("APP_REGION", "ap-southeast-1");

Process child = builder.start();
~~~

Changes in this map apply to the environment of the child process created by the builder. They do not modify the parent JVM's environment.

System properties can be set for a child JVM by passing `-D` in the command:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-Dapp.mode=batch",
    "-Dapp.region=ap-southeast-1",
    "-jar",
    "worker.jar"
);
Process child = builder.start();
~~~

Here:

- `-Dapp.mode=batch` is a JVM option of the child process.
- `APP_MODE` in `builder.environment()` is an environment variable of the child process.
- Neither value automatically alters system properties or the environment of the parent JVM.

### 6.1. Inheriting and removing environment entries

By default, the `ProcessBuilder` environment is initialized from the parent process's current environment. Keys can be modified, added, or removed before calling `start()`:

~~~java
Map<String, String> env = builder.environment();
env.put("APP_MODE", "worker");
env.remove("UNNEEDED_VARIABLE");
~~~

Do not clear the entire environment arbitrarily. The child process may require `PATH`, `SystemRoot`, authentication variables, or OS-required variables. Modify only keys belonging to the application contract and test on the target OS.

### 6.2. Managing output and exit code

Process management is more than setting the environment. You must consume stdout/stderr, wait for the process, and handle the exit code to avoid deadlocks from full pipes:

~~~java
ProcessBuilder builder = new ProcessBuilder("java", "-jar", "worker.jar");
builder.redirectErrorStream(true);

Process process = builder.start();
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream()))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}

int exitCode = process.waitFor();
if (exitCode != 0) {
    throw new IllegalStateException("Worker exited with " + exitCode);
}
~~~

Real-world code needs timeouts, cancellation, explicit encoding, and interruption handling.

## 7. JVM Options Differ from System Properties

Not every argument starting with a hyphen is a system property.

| Type | Example | Meaning |
|---|---|---|
| System property | `-Dapp.mode=prod` | Adds key/value into system properties |
| Standard launcher option | `-cp app.jar`, `-jar app.jar` | Controls launcher/class loading |
| JVM option | `-Xmx2g` | Configures maximum heap |
| HotSpot option | `-XX:+UseG1GC` | Configures collector on HotSpot |
| Application argument | `--port=8080` after app name | Parsed by the application |

~~~bash
java -Xms1g -Xmx2g -XX:+UseG1GC -Dapp.mode=prod -jar service.jar --port=8080
~~~

In this command:

- `-Xms1g`, `-Xmx2g`, `-XX:+UseG1GC` are JVM/HotSpot options.
- `-Dapp.mode=prod` is a system property.
- `--port=8080` follows `-jar service.jar`, making it an application argument.

Do not read `System.getProperty("Xmx")` expecting to get the heap size. The `-Xmx` JVM option does not create a system property named `Xmx`. Use `Runtime.maxMemory()` or management APIs to observe the heap limit.

## 8. Common Standard System Properties

| Property | Information |
|---|---|
| `java.version` | Java runtime version |
| `java.vendor` | Runtime vendor |
| `java.home` | Runtime installation directory |
| `java.vm.name` | VM name |
| `java.vm.version` | VM version |
| `os.name` | Operating system name |
| `os.arch` | System architecture |
| `os.version` | Operating system version |
| `file.separator` | Platform file path separator |
| `path.separator` | Path entry separator |
| `line.separator` | Platform line-break string |
| `user.name` | User name reported by runtime |
| `user.home` | Home directory |
| `user.dir` | Process working directory |
| `file.encoding` | Default charset related to file/text APIs per JDK |

The exact list and semantics of certain properties may depend on the JDK. Do not overwrite standard properties like `java.home`, `os.name`, or `file.separator` to spoof a platform.

### 8.1. Default encoding and version differences

Since JDK 18, UTF-8 is the default charset per JEP 400 in typical environments. Some configurations/implementations may still allow customization under JDK rules. Do not assume all older JDKs use UTF-8 or rely on `file.encoding` as a portable way to change encoding per file.

When reading/writing files or network payloads, it is best to specify the charset explicitly:

~~~java
Files.readString(path, StandardCharsets.UTF_8);
~~~

This makes the encoding contract explicit rather than dependent on the process's default charset.

## 9. Environment Variable Naming and Portability

Environment variables are typically named in uppercase with underscores:

~~~text
APP_MODE
APP_HTTP_PORT
DATABASE_URL
JAVA_TOOL_OPTIONS
~~~

System properties typically use a dot-separated namespace:

~~~text
app.mode
app.http.port
database.url
~~~

This is a convention, not a mandatory rule. Applications should define clear variable and property names, avoiding inconsistent near-duplicates.

### 9.1. OS-dependent case sensitivity

On POSIX systems, environment variable names are typically case-sensitive:

~~~text
APP_MODE differs from app_mode
~~~

On Windows, environment variable names are typically handled case-insensitively by the process/OS environment. For portability, always use consistent casing and never define two keys differing only by case.

### 9.2. Environment values are always strings

~~~text
APP_PORT=8080
APP_ENABLED=true
APP_TIMEOUT=2s
~~~

Java reads all of them as `String`. The application must parse according to schema and unit rules. `2s` cannot be parsed by `Integer.parseInt` without duration conversion logic.

## 10. Precedence Rules Across Configuration Sources

Java does not define a universal precedence order among application defaults, environment variables, system properties, and command-line arguments. That is a decision for the framework or application.

A common order:

~~~text
Application default
    < Configuration file
    < Environment variable
    < System property
    < Application command-line argument
~~~

This order is only an example convention. Some frameworks use different orders; read the configuration contract of the framework in use.

Example configuration resolution:

~~~java
static String configValue(
        String propertyName,
        String environmentName,
        String defaultValue) {
    String property = System.getProperty(propertyName);
    if (property != null) {
        return property;
    }
    String environment = System.getenv(environmentName);
    if (environment != null && !environment.isBlank()) {
        return environment;
    }
    return defaultValue;
}
~~~

In the example, the system property takes precedence over the environment variable. If the property exists but is empty, it still takes precedence; if empty strings should count as unset, check `isBlank()` explicitly.

### 10.1. Do not leave precedence implicit

An application may receive the same key from multiple sources:

~~~text
APP_PORT=9000
-Dapp.port=8080
--port=7000
~~~

Without defined precedence, operators cannot easily tell which port the service actually listens on. Document precedence, log effective values safely, validate after resolution, and avoid logging secrets.

### 10.2. Resolve once or read on every access?

There are two approaches:

- **Startup snapshot:** read configuration at startup, parse into an immutable object, and use it throughout the service lifecycle.
- **Dynamic lookup:** read the property or config service on each use to support runtime changes.

A startup snapshot is easier to reason about and avoids global mutable state. Dynamic lookup should only be used when the application has a clear reload contract, synchronization, and validation on update.

Many libraries read a system property once in a static initializer or during singleton creation. Calling `System.setProperty()` afterward does not automatically reconfigure those libraries.

## 11. Environment Variables for the JVM Launcher

Certain environment variables are used by the launcher or JVM to accept startup options. They differ from application variables like `APP_MODE`.

### 11.1. JAVA_TOOL_OPTIONS

`JAVA_TOOL_OPTIONS` allows passing certain JVM options when the VM is initialized, useful in environments where editing the command line directly is difficult:

~~~bash
export JAVA_TOOL_OPTIONS="-Dapp.mode=prod -Xms512m -Xmx2g"
java -jar service.jar
~~~

Its contents are processed by the JVM/launcher according to implementation rules. It can affect multiple Java processes launched from that environment; be careful with tools, agents, and child processes.

### 11.2. JDK_JAVA_OPTIONS

Since JDK 9, the launcher supports `JDK_JAVA_OPTIONS` to prepend options to the Java launcher command line. The launcher may print a message noting that this variable is being used.

~~~bash
export JDK_JAVA_OPTIONS="-Dapp.mode=prod"
java -jar service.jar
~~~

This is a variable for the Java launcher, not an application system property named `JDK_JAVA_OPTIONS`.

### 11.3. _JAVA_OPTIONS

`_JAVA_OPTIONS` is supported by some HotSpot distributions as an option-passing mechanism, but it is not a portable Java SE interface. Do not rely on it when deploying across multiple vendors/JVMs without verifying support.

### 11.4. Prioritize controlling startup configuration

Launcher variables can cause the JVM to receive extra options beyond the command line visible to operators. When debugging configuration:

- Inspect the process's actual command line.
- Inspect the environment supplied by the service manager/container.
- Check startup output for injected options.
- Use `jcmd <pid> VM.flags` and runtime APIs to verify effective configuration.

Do not place secrets in launcher variables if values could be exposed via the process environment, diagnostic output, or logs.

## 12. Runtime APIs for Observing Process and JVM

System properties and environment variables provide configuration. Other APIs allow observing the runtime:

~~~java
Runtime runtime = Runtime.getRuntime();

long maxHeap = runtime.maxMemory();
long totalHeap = runtime.totalMemory();
long freeHeap = runtime.freeMemory();

int processors = runtime.availableProcessors();
~~~

These values mean:

- `maxMemory()`: maximum heap limit the JVM may use under current configuration.
- `totalMemory()`: heap capacity currently held/committed by the JVM per the API.
- `freeMemory()`: free space within the heap currently allocated to the JVM, not total free process memory.
- `availableProcessors()`: number of processors the JVM recognizes as usable; in container-aware JDKs, this may reflect CPU limits.

Do not confuse these APIs with system properties. `-Xmx` is a JVM option; `Runtime.maxMemory()` is how to observe the effective heap limit.

## 13. Security and Sensitive Data

Both system properties and environment variables can contain sensitive data. Both can be exposed via startup logs, privileged process inspection, crash reports, support bundles, child process environments, or monitoring agents.

Do not log all of `System.getProperties()` or `System.getenv()` in production. Log only safe keys and filtered values.

### 13.1. Avoid secrets on the command line

On some OSes, a process's command line can be viewed by users or tools with appropriate privileges. Passing a password via `-Ddb.password=...` can expose secrets in the process command line or diagnostic output.

Prefer secret managers, properly permissioned secret files, or platform credential mechanisms. Environment variables are not automatically secure either; understand how your runtime/container stores and exposes them.

### 13.2. SecurityManager and permission checks

Older JDKs may apply SecurityManager checks when reading system properties or the environment. SecurityManager was deprecated for removal in JDK 17 and lost the ability to be enabled as a protection mechanism starting in JDK 24. For modern applications, do not design new sandboxes around SecurityManager; use OS/container isolation and supported security mechanisms.

If maintaining an application running on older JDKs, consult the documentation for that exact version because some APIs may throw `SecurityException` when access is restricted.

## 14. Example: Resolving Service Configuration

An application can use environment variables for deployment and system properties to override for a single run:

~~~java
public record ServiceConfig(String mode, int port, Duration timeout) {
    static ServiceConfig load() {
        String mode = value("app.mode", "APP_MODE", "dev");
        int port = positiveInt(
            value("app.port", "APP_PORT", "8080"), "app.port"
        );
        Duration timeout = Duration.parse(
            value("app.timeout", "APP_TIMEOUT", "PT5S")
        );
        return new ServiceConfig(mode, port, timeout);
    }

    private static String value(
            String property,
            String environment,
            String defaultValue) {
        String fromProperty = System.getProperty(property);
        if (fromProperty != null) {
            return fromProperty;
        }
        String fromEnvironment = System.getenv(environment);
        if (fromEnvironment != null && !fromEnvironment.isBlank()) {
            return fromEnvironment;
        }
        return defaultValue;
    }

    private static int positiveInt(String raw, String key) {
        try {
            int value = Integer.parseInt(raw);
            if (value > 0) {
                return value;
            }
        } catch (NumberFormatException ignored) {
            // Report consistent error below.
        }
        throw new IllegalArgumentException(
            key + " must be a positive integer"
        );
    }
}
~~~

Launch:

~~~bash
APP_MODE=prod APP_PORT=9000 java -Dapp.port=8080 -jar service.jar
~~~

With the precedence in the example, the result is:

- `mode = prod` from the environment.
- `port = 8080` from the system property because properties take precedence.
- `timeout = PT5S` from the default.

Config is constructed as an immutable record at startup. If reloading is required, create a new config snapshot and publish it thread-safely instead of mutating individual global properties while requests are in flight.

## 15. Example: Passing Configuration to a Child Process

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java", "-Dworker.mode=scheduled", "-jar", "worker.jar"
);

builder.environment().put("WORKER_QUEUE", "reports");
builder.environment().put("WORKER_BATCH_SIZE", "200");

Process worker = builder.start();
~~~

Worker reads:

~~~java
String mode = System.getProperty("worker.mode");
String queue = System.getenv("WORKER_QUEUE");
int batchSize = Integer.parseInt(
    System.getenv().getOrDefault("WORKER_BATCH_SIZE", "50")
);
~~~

The parent process does not receive back the worker's property or environment changes. The child process is an independent process with its own runtime state and environment.

## 16. Verifying Effective Configuration While a Service Runs

When an application receives the wrong configuration, check both input sources and effective values:

1. Check the launch command, placement of `-D`, and application arguments.
2. Check the environment from the shell, service manager, or container spec.
3. Check launcher variables such as `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS`.
4. Check whether code/frameworks read properties at startup or on each use.
5. Inspect values after precedence resolution.
6. Check whether child processes receive the right environment/arguments.

Useful commands:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

Commands and output depend on the JDK. `VM.system_properties` can print sensitive values if the application stores secrets in properties; handle output carefully.

In Java code, log selectively:

~~~java
logger.info("Runtime mode: {}", config.mode());
logger.info("HTTP port: {}", config.port());
~~~

Do not log passwords, tokens, private keys, or the full environment.

## 17. Common Configuration Errors

| Error | Cause | Fix |
|---|---|---|
| `System.getProperty("APP_MODE")` returns null | Value was set as an environment variable | Use `System.getenv("APP_MODE")` |
| `System.getenv("app.mode")` returns null | System property set via `-Dapp.mode` | Use `System.getProperty("app.mode")` |
| `-D...` has no effect | Placed after `-jar` or main class name | Move JVM options before the entry point |
| Changing property doesn't reconfigure library | Library read/cached property at startup | Use official reload API or restart |
| Changing shell environment doesn't affect running process | Process receives environment at creation | Restart process or use config reload |
| Child process doesn't receive parent property | System properties are not automatically inherited | Pass `-D` in ProcessBuilder command |
| Child process receives unwanted variables | Environment is inherited by default | Control `ProcessBuilder.environment()` |
| JVM option doesn't appear in properties | `-X`/`-XX` are not system properties | Use `jcmd`, Runtime, or management APIs |
| Invalid boolean value becomes false | `Boolean.parseBoolean` treats any string other than true as false | Validate input explicitly |
| Configuration behaves differently between Windows and Linux | Case sensitivity and shell syntax differ | Standardize names and variable syntax |
| Secrets appear in logs | Dumping all properties/environment | Allowlist keys and redact sensitive data |

## 18. Configuration Design Checklist

- [ ] Define key names for system properties and environment variables.
- [ ] Document which source has higher precedence.
- [ ] Distinguish JVM options from application arguments.
- [ ] Place `-D` before `-jar` or main class name.
- [ ] Parse and validate type, range, and unit of every value.
- [ ] Decide whether configuration is read once at startup or supports reload.
- [ ] If reloading, publish a consistent snapshot with thread-safe synchronization.
- [ ] Do not assume child processes inherit the parent's system properties.
- [ ] Control the environment passed by `ProcessBuilder` to children.
- [ ] Never log full properties/environment or secrets.
- [ ] Check launcher-injected options in production.
- [ ] Verify behavior on the exact target JDK, OS, and container runtime.

## 19. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| System properties and environment variables are the same | Two distinct sources read by two different APIs |
| `-Dapp.mode=prod` creates an environment variable | It creates a system property in the launched JVM |
| `APP_MODE=prod` automatically creates a system property | Java only reads it via `System.getenv`, unless an app/framework maps it |
| `System.setProperty` modifies the OS environment | It only modifies system properties in the current JVM |
| Java has a portable `System.setenv` | Java SE has no standard API to modify the current process's environment |
| System properties automatically propagate to child processes | Pass `-D` in the child's command |
| Changing an environment variable in the shell updates running processes | A process receives its environment at launch time |
| `-Xmx` is a system property | It is a JVM option; use Runtime/management APIs to observe heap |
| Every property is read dynamically by libraries | Many libraries cache values at startup or class initialization |
| Configuration precedence order is defined by Java | The application/framework must define precedence |
| Environment variables are always case-sensitive | Behavior depends on the OS; design consistent names for portability |

## Key Takeaways

System properties are string configuration belonging to the current process's Java runtime, read via `System.getProperty()` and modifiable via `System.setProperty()`. Environment variables come from the OS/process environment and are read via `System.getenv()`; Java SE provides no portable setter for the current process's environment. Child processes typically inherit the environment upon creation, whereas the parent JVM's system properties do not automatically propagate to children; specify `-D` in the child process command if needed.

Distinguish system properties from JVM options like `-Xmx`/`-XX` and application arguments after `-jar`. Define explicit precedence among defaults, files, environment, system properties, and command-line arguments; parse/validate values and decide between startup configuration or reload. Inspect launcher options and process environment when debugging. Never dump full configuration or expose secrets in command lines or logs. Proper configuration scoping keeps applications consistent across local runs, service managers, and containers.
