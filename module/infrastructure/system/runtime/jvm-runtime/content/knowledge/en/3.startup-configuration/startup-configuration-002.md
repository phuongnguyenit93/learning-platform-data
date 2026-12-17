# Distinguishing JVM Options, System Properties, and Application Arguments

When launching a Java program, a single command line can simultaneously contain memory configuration, garbage collector selection, system properties, and business parameters. They look similar because they all appear after the `java` command, yet they are processed at different layers and read using different APIs.

Properly distinguishing these three groups helps you configure the runtime intentionally, avoid passing parameters to the wrong target, and explain why a particular value appears in logs or in a running process.

- **JVM options** control the virtual machine, such as heap, stack, garbage collector, JIT, or agents.
- **System properties** are string key–value pairs in the Java environment, typically set at startup using the `-D` option.
- **Application arguments** are data passed to the `main(String[] args)` method for the application itself to process.

## 1. What Parts Make Up a Launch Command?

The Java launcher parses the command line before invoking the `main` method. For standard class execution, the general structure is:

~~~text
java [JVM and launcher options] <main-class-name> [application-arguments...]
~~~

Example:

~~~shell
java -Xms512m -Xmx2g -XX:+UseG1GC -Dapp.profile=prod -Duser.timezone=UTC -cp build/app.jar com.example.Main --port 8080 --config conf/prod.yml
~~~

In this example:

| Component | Example | Processed By? | Purpose |
|---|---|---|---|
| JVM options | `-Xms512m`, `-Xmx2g`, `-XX:+UseG1GC` | JVM | Configures heap and garbage collector |
| System property option | `-Dapp.profile=prod` | Java launcher/JVM | Creates a system property named `app.profile` |
| Launcher option | `-cp build/app.jar` | Java launcher | Specifies where to locate classes |
| Main class | `com.example.Main` | Java launcher | Specifies the class containing the program entry point |
| Application arguments | `--port 8080`, `--config conf/prod.yml` | Application | Configures application functionality |

Items in the table may sit on the same command line, yet they do not share the same meaning. In particular, `-D` is a launch option used to set a system property; the system property itself is the value that Java code reads after the JVM starts.

You can visualize the separation as follows:

~~~mermaid
flowchart TD
    A["Command java ..."] --> B["Java launcher parses command"]
    B --> C["JVM options<br/>-Xms, -Xmx, -XX"]
    B --> D["System property option<br/>-Dkey=value"]
    B --> E["Launcher option<br/>-cp, -jar, -m"]
    B --> F["Main class / JAR / module"]
    F --> G["main(String[] args)"]
    C --> H["JVM runs application"]
    D --> H
    E --> H
    G --> H
~~~

The exact order and syntax depend on class, JAR, or module launch mode. The critical landmark is the main class name, JAR filename, or module selection: arguments appearing after that landmark are passed to the application.

## 2. JVM Options: Configuring How the Virtual Machine Operates

JVM options are passed at startup to control virtual machine resources and behavior. Common groups include:

| Group | Example | Meaning |
|---|---|---|
| Heap | `-Xms512m`, `-Xmx2g` | Initial heap and maximum heap limit |
| Thread stack | `-Xss1m` | Stack size for each platform thread |
| Garbage collector | `-XX:+UseG1GC` | Selects G1 GC on HotSpot |
| Memory ratio | `-XX:MaxRAMPercentage=75` | Selects the maximum heap percentage of memory considered by the JVM |
| Assertion | `-ea` | Enables Java assertion checking |
| Agent | `-agentlib:jdwp=...` | Loads an agent, for example for debugging |
| GC logging | `-Xlog:gc*` | Enables GC logging on JDK 9 and later |

### 2.1. Common Option Categories

- Standard or launcher options such as `-cp`, `--class-path`, `-jar`, `-m`, `-D`, `-ea`.
- Extended options starting with `-X`, such as `-Xms`, `-Xmx`, `-Xss`.
- Advanced HotSpot options typically starting with `-XX:`, such as `-XX:+UseG1GC` or `-XX:MaxRAMPercentage=75`.

Informal usage often groups all of these into the options section before the main class. However, not every option is an internal JVM flag: `-cp` is a Java launcher option for setting the class path, while `-Xmx` controls the VM heap. When reading documentation, identify the exact component that receives and handles each option.

### 2.2. Valued Options and Boolean Flags

Some options take a value:

~~~shell
-Xms512m
-Xmx2g
-Xss1m
-XX:MaxRAMPercentage=75
~~~

Some HotSpot options enable or disable a flag:

~~~shell
-XX:+UseG1GC
-XX:-UseG1GC
~~~

The `+` sign typically enables a flag and `-` disables it. Flag names and default values can change across JDK versions or JVM distributions. Do not copy an old set of flags to a new runtime without verifying support.

### 2.3. JVM Options Must Be Placed Before the Application Entry Point

Correct:

~~~shell
java -Xmx2g -Dapp.profile=prod com.example.Main --port 8080
~~~

Incorrect for configuring the JVM:

~~~shell
java com.example.Main -Xmx2g -Dapp.profile=prod
~~~

In the second command, `-Xmx2g` and `-Dapp.profile=prod` sit after the main class and are therefore passed into the application's `args`. They are no longer interpreted by the Java launcher as JVM startup options.

## 3. System Properties: Configuration Data at the Java Runtime Level

A system property is an entry in the Java process's set of system properties. Each property has a `String` name and value. Java provides these primary APIs:

~~~java
String value = System.getProperty("app.profile");
String valueOrDefault = System.getProperty("app.profile", "dev");

System.setProperty("app.profile", "test");
System.clearProperty("app.profile");
~~~

### 3.1. Setting Properties with `-D`

Syntax:

~~~text
-D<property-name>=<value>
~~~

Example:

~~~shell
java -Dapp.profile=prod -Duser.timezone=UTC com.example.Main
~~~

In Java code:

~~~java
public class Main {
    public static void main(String[] args) {
        String profile = System.getProperty("app.profile", "dev");
        String timezone = System.getProperty("user.timezone", "not-set");

        System.out.println("profile = " + profile);
        System.out.println("timezone = " + timezone);
    }
}
~~~

If the `app.profile` property is absent, the two-argument overload of `System.getProperty` returns the default value `dev`. If the property was passed via `-D`, the code reads the corresponding value, unless another part of the program modifies it.

### 3.2. Reading, Modifying, and Listing System Properties

Commonly used APIs:

| API | Purpose |
|---|---|
| `System.getProperty(key)` | Reads a property |
| `System.getProperty(key, defaultValue)` | Reads a property and provides a default value |
| `System.setProperty(key, value)` | Sets or modifies a property in the current process |
| `System.clearProperty(key)` | Removes a property |
| `System.getProperties()` | Retrieves the current properties set |

Example listing properties:

~~~java
System.getProperties().forEach((key, value) -> {
    System.out.println(key + "=" + value);
});
~~~

Common properties provided by the JDK include:

| Property | Example Meaning |
|---|---|
| `java.version` | Java runtime version |
| `java.vendor` | Runtime vendor |
| `java.home` | Runtime installation directory |
| `user.dir` | Current working directory |
| `user.home` | User's home directory |
| `user.timezone` | Default timezone configured for the runtime |
| `file.encoding` | Default charset used by the runtime according to the JDK version's rules |

Do not assume every property can alter runtime behavior after the application has started. A library may read a property once at startup and cache the result in an internal variable. Changing the property later does not automatically update the cached variable.

### 3.3. `System.setProperty` Does Not Replace JVM Options

Example:

~~~java
System.setProperty("app.profile", "prod");
~~~

This line modifies a property in the current process. It cannot change the maximum heap set by `-Xmx`, switch the running garbage collector, or make a JVM option take effect retroactively.

Distinguish between:

- `-Xmx2g`: configures the heap limit at JVM startup.
- `-Dapp.profile=prod`: initializes a property named `app.profile` with value `prod`.
- `System.setProperty("app.profile", "prod")`: changes the property programmatically after the JVM has started.

## 4. Application Arguments: Data Passed to `main`

Application arguments are the arguments appearing after the main class, JAR filename, or module entry point. In a traditional Java application, they are received in the `String[] args` array:

~~~java
public class Main {
    public static void main(String[] args) {
        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d] = %s%n", i, args[i]);
        }
    }
}
~~~

Run:

~~~shell
java com.example.Main --port 8080 --profile prod
~~~

The application receives:

~~~text
args[0] = --port
args[1] = 8080
args[2] = --profile
args[3] = prod
~~~

Java does not automatically understand `--port` or `--profile`. The application or a command-line parsing library must interpret them. If you want to support `--port=8080` syntax, the program must include corresponding parsing logic.

Simple handling example:

~~~java
public class Main {
    public static void main(String[] args) {
        int port = 8080;

        for (int i = 0; i < args.length; i++) {
            if ("--port".equals(args[i]) && i + 1 < args.length) {
                port = Integer.parseInt(args[++i]);
            }
        }

        System.out.println("Listening port: " + port);
    }
}
~~~

Production programs typically use a command-line parsing library to support default values, type validation, error messages, and help output.

### 4.1. Running an Application from a JAR

With `-jar` mode:

~~~shell
java -Xmx2g -Dapp.profile=prod -jar app.jar --port 8080 --verbose
~~~

- `-Xmx2g` configures the JVM.
- `-Dapp.profile=prod` creates a system property.
- `app.jar` is the JAR executed by the launcher.
- `--port 8080 --verbose` are passed to the application entry point in the JAR.

If you write:

~~~shell
java -jar app.jar -Xmx2g -Dapp.profile=prod
~~~

then the two strings after the JAR filename are application arguments. The JVM does not apply them as a heap option or system property.

### 4.2. Running a Modular Application

With a modular application:

~~~shell
java --module-path mods -Dapp.profile=prod -m com.example.app/com.example.Main --port 8080
~~~

The launcher selects the module and main class via `-m`. Arguments after the entry point are passed to the application.

## 5. Distinguishing System Properties from Environment Variables

Both system properties and environment variables are commonly used to configure applications, but they belong to two different mechanisms.

| Criterion | System Property | Environment Variable |
|---|---|---|
| Common setup source | `-Dkey=value`, `System.setProperty` | Shell, OS, container, or deployment platform |
| Reading API | `System.getProperty("key")` | `System.getenv("KEY")` |
| Value type | String | String |
| Scope | Current Java process | Environment inherited by the process |
| Mutability in Java | Can use `System.setProperty` | Java provides no standard API to modify the current process's environment |

Example:

~~~shell
java -Dapp.profile=staging com.example.Main
~~~

~~~java
String profileProperty = System.getProperty("app.profile");
String profileEnvironment = System.getenv("APP_PROFILE");
~~~

These two reads retrieve data from two different sources. The JVM does not automatically map `APP_PROFILE` to `app.profile`. A framework or application may implement its own mapping rules and precedence order.

## 6. Combined Example: Configuring a Java Service

Suppose a service needs a heap limit, an appropriate GC enabled, a deployment environment selected, and a listening port passed from the command line.

Launch command:

~~~shell
java -Xms512m -Xmx2g -XX:+UseG1GC -Dapp.profile=production -Duser.timezone=UTC -jar service.jar --port 8080 --config /etc/service/app.yml
~~~

The application reads from each source:

~~~java
public class ServiceMain {
    public static void main(String[] args) {
        String profile = System.getProperty("app.profile", "local");
        String timezone = System.getProperty("user.timezone", "default");

        int port = 8080;
        String configPath = "application.yml";

        for (int i = 0; i < args.length; i++) {
            if ("--port".equals(args[i]) && i + 1 < args.length) {
                port = Integer.parseInt(args[++i]);
            } else if ("--config".equals(args[i]) && i + 1 < args.length) {
                configPath = args[++i];
            } else {
                throw new IllegalArgumentException("Unknown or incomplete argument: " + args[i]);
            }
        }

        System.out.println("profile = " + profile);
        System.out.println("timezone = " + timezone);
        System.out.println("port = " + port);
        System.out.println("config = " + configPath);
    }
}
~~~

Responsibilities are clearly separated:

- The JVM receives heap and garbage collector settings before the application starts running.
- The Java runtime holds `app.profile` and `user.timezone` in system properties.
- The application parses `--port` and `--config` to configure service behavior.

This example illustrates the separation of responsibilities. In a real framework, the parser may additionally support `--port=8080` syntax, configuration files, environment variables, and custom precedence rules.

## 7. Configuration Precedence Is Determined by the Application

A service often receives the same setting from multiple sources: defaults in code, configuration files, environment variables, system properties, and command-line arguments. The JVM does not mandate a universal precedence order across all application configuration sources.

An application might choose an order such as:

~~~text
Default value
    ↓
Configuration file
    ↓
Environment variable
    ↓
System property
    ↓
Command-line argument
    ↓
Final value
~~~

This is merely a common design convention; a framework may choose a different order. When operating a service, check the framework documentation or configuration code to know which source wins on conflict.

It is good practice to log the configuration source at startup when helpful, while avoiding logging sensitive values. This helps analyze why a service is running with an unexpected profile, port, or connection limit.

## 8. Inspecting Configuration of a Running Process

When a Java service runs with unexpected heap or property values, inspect the process directly rather than only re-reading the deployment command.

### 8.1. Observing from Inside the Application

You can read the JVM input arguments received:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

public class RuntimeDiagnostics {
    public static void printRuntimeConfiguration() {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

        System.out.println("JVM input arguments:");
        runtime.getInputArguments().forEach(System.out::println);

        System.out.println("app.profile = " + System.getProperty("app.profile"));
        System.out.println("java.version = " + System.getProperty("java.version"));
    }
}
~~~

`RuntimeMXBean.getInputArguments()` returns the input arguments passed to the JVM, not the `main` method's argument array. To inspect application arguments, record or parse `args` separately.

### 8.2. Using `jcmd` from the JDK

On a machine with a JDK and appropriate process access permissions, find the application's PID and run:

~~~shell
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

These commands help inspect:

- `VM.command_line`: the command line and options used to launch the VM.
- `VM.flags`: current VM flags reported by HotSpot.
- `VM.system_properties`: the process's set of system properties.

Diagnostic commands may expose environment information or sensitive configuration. Handle output according to your system's access control and log retention policies.

### 8.3. Checking Supported Options

JVM flags, especially `-XX` flags, can vary by vendor and JDK version. You can check the help output of the runtime in use:

~~~shell
java -version
java -help
java -X
~~~

On HotSpot, the following command prints the list of flags along with their current values:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Do not assume a flag is valid just because it worked on another machine. Verify the runtime version, vendor, and actual startup result.

## 9. Common Configuration Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| Heap does not change despite `-Xmx` being specified | Option placed after main class or after JAR filename | Check actual launch command and `jcmd <pid> VM.flags` |
| `System.getProperty("app.profile")` returns null | `-D` not passed, wrong property name, or configuration comes from another source | Check `VM.system_properties` and configuration-reading code |
| `args` contains the string `-Dapp.profile=prod` | `-D` placed after main class/JAR | Move `-D` before the application entry point |
| Application does not recognize `--port` | Missing parser or mismatched syntax | Check parser and log received arguments |
| Changing property has no effect on behavior | Library already read and cached the value at startup | Check when the property is read and where configuration is stored |
| JVM rejects a `-XX` flag | Flag unsupported or syntax differs in current version | Check help output and documentation for the exact JDK version |

Another common mistake is confusing environment variables with system properties. If deployment sets `APP_PROFILE=prod`, but the code only calls `System.getProperty("app.profile")`, the value may not be found. Verify clearly which source the application reads.

Avoid putting passwords, tokens, or secret keys in application arguments or system properties when safer secret management options exist. Command lines and diagnostic data can be logged or exposed to users with process inspection permissions.

## 10. Takeaways

- JVM options control the runtime, such as heap, stack, GC, agents, and VM flags.
- System properties are key–value data inside the Java process; `-Dkey=value` is the standard way to set them at startup.
- Application arguments are passed to `main(String[] args)`; the application parses them and decides their meaning.
- Launcher options such as `-cp`, `-jar`, and `-m` select how the launcher locates and runs the program.
- Startup options must precede the application entry point; strings after the entry point are passed as application arguments.
- Environment variables and system properties are two separate sources; the JVM does not map between them automatically.
- There is no universal configuration precedence order for all applications; check the rules of your application or framework.

When reading a `java` command, locate the application entry point first, then classify each component by its recipient: launcher, JVM, system properties, or application code. This reading approach quickly determines whether a setting affects the runtime or is simply passed into the program as input data.
