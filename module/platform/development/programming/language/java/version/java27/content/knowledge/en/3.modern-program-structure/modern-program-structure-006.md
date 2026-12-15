# Command-Line Arguments, Environment Variables, and Exit Codes

## 1. Three Communication Channels Between a Program and Its Runtime Environment

A command-line Java program typically receives data from three sources: arguments passed at launch, environment variables supplied by the operating system or deployment platform, and the exit code returned when the process terminates. These three mechanisms serve different roles:

- **Command-line arguments** describe the specific request for a single run, such as output format, input file, or execution mode.
- **Environment variables** provide configuration tied to the runtime environment, such as output directory, service address, or environment name.
- **Exit codes** indicate whether the process completed successfully or failed so that the shell, script, CI/CD pipeline, or parent process can handle the outcome accordingly.

Overall data flow:

~~~mermaid
flowchart TD
    A[Shell, scheduler, or parent process] -->|Arguments| B[Java launcher]
    A -->|Environment| C[Process environment]
    B --> D[main(String[] args)]
    C --> E[System.getenv]
    D --> F[Application validates and executes]
    E --> F
    F -->|System.exit status or main finishes| G[Exit status]
    G --> H[Shell, CI/CD, or parent process]
~~~

Java provides APIs to read these values. Environment variable naming conventions, argument formats, and the meaning of each exit code form a contract designed by the application; they must be clearly documented so users and automated tools invoke the program consistently.

## 2. Receiving and Reading Command-Line Arguments

With the traditional entry point, the Java launcher calls the method:

~~~java
public static void main(String[] args)
~~~

Each element in the **args** array is an argument passed to the program by the shell. An empty array means the user passed no application arguments. Arguments are always strings; if numbers, booleans, dates, or paths are needed, the application must parse and validate the values before use.

Example:

~~~java
public class Greeting {
    public static void main(String[] args) {
        if (args.length == 0) {
            System.out.println("Hello!");
            return;
        }

        String name = args[0];
        System.out.println("Hello, " + name + "!");
    }
}
~~~

Compile and run:

~~~bash
javac -d out Greeting.java
java -cp out Greeting "Nguyen An"
~~~

In this example, the shell processes the quotation marks and passes a single argument containing a space into Java. The quotation marks usually do not appear in the value inside **args**. Syntax for grouping arguments containing spaces can differ between Bash, PowerShell, and other shells; verify the syntax of the shell in use.

Arguments for the Java launcher and arguments for the application belong in two different positions. JVM options such as **-Xmx** or system properties such as **-Dapp.mode=production** are placed before the class name or the **-jar** option. Everything appearing after the main class name or JAR filename is passed to the application.

~~~bash
java -Dapp.mode=production -jar report-cli.jar --format csv
~~~

Here **app.mode** is read with **System.getProperty("app.mode")**; the application's **args** array receives two elements: **--format** and **csv**. System properties and environment variables are two separate mechanisms.

## 3. Parsing and Validating Arguments

Do not access **args[0]** or **args[1]** before checking the array length. Likewise, do not convert a string to a number or path and use it immediately without handling invalid input.

For a small CLI, you can check the argument count and option names directly:

~~~java
if (args.length != 2 || !"--format".equals(args[0])) {
    System.err.println("Usage: report-cli --format <csv|json>");
    return;
}

String format = args[1].toLowerCase(java.util.Locale.ROOT);
if (!java.util.Set.of("csv", "json").contains(format)) {
    System.err.println("Format must be csv or json");
    return;
}
~~~

For numeric values, use an appropriate parsing method and catch format errors:

~~~java
int limit;
try {
    limit = Integer.parseInt(rawLimit);
} catch (NumberFormatException exception) {
    System.err.println("Limit must be an integer");
    return;
}

if (limit < 1 || limit > 10_000) {
    System.err.println("Limit must be between 1 and 10000");
    return;
}
~~~

The application should validate both syntax and semantics: whether required options were supplied, whether two options conflict, whether values fall within allowed ranges, and whether paths are accessible. Error messages should state concise usage instructions and avoid printing stack traces for ordinary input errors.

When a CLI has many options, data types, subcommands, help text, and shell completion, consider a well-maintained command-line parsing library. Regardless of the library used, the argument contract still needs to be documented and tested.

## 4. Reading Environment Variables in Java

Environment variables are inherited by the process from its launch environment. Java reads a variable by name using **System.getenv(String)**:

~~~java
String outputDirectory = System.getenv("REPORT_OUTPUT_DIR");

if (outputDirectory == null || outputDirectory.isBlank()) {
    System.err.println("REPORT_OUTPUT_DIR is required");
    return;
}
~~~

If the variable does not exist, the method returns **null**. If the variable exists but its value is empty or whitespace-only, the application must decide whether that constitutes valid configuration. Do not assume an environment variable is always populated.

You can retrieve the entire map of environment variables via **System.getenv()**:

~~~java
Map<String, String> environment = System.getenv();
String region = environment.get("APP_REGION");
~~~

The returned map is read-only and does not allow the application to modify the current process's own environment. Modifying environment variables of a running process is not supported via standard Java APIs. Pass required configuration into application components through parameters or a configuration object to make them easy to test.

Environment variable names are commonly uppercase with underscores, such as **APP_REGION** or **REPORT_OUTPUT_DIR**. This is a widespread convention, not a Java syntax requirement. Case sensitivity of variable names depends on the operating system; therefore, choose a consistent casing convention and use the exact same name in deployment documentation.

## 5. Distinguishing Environment Variables from System Properties

Environment variables belong to the process environment and are typically supplied to the application by the deployment platform. System properties are JVM properties, usually set via the **-D** option or in Java code.

| Need | Mechanism | How to Read |
|---|---|---|
| Configuration supplied by OS/container | Environment variable | **System.getenv("APP_REGION")** |
| Configuration specific to a JVM run | System property | **System.getProperty("app.mode")** |
| Argument for a program invocation | Command-line argument | **args[index]** |

Example running with both a system property and an environment variable:

~~~bash
APP_REGION=ap-southeast-1 java -Dapp.mode=production -jar report-cli.jar --format csv
~~~

The environment variable assignment syntax in the example above is for POSIX-style shells. In PowerShell, you can set the variable before running:

~~~powershell
$env:APP_REGION = "ap-southeast-1"
java -Dapp.mode=production -jar report-cli.jar --format csv
~~~

Do not confuse **System.getProperty("APP_REGION")** with **System.getenv("APP_REGION")**. The two calls read two different configuration spaces; setting an environment variable does not automatically create a system property of the same name.

A common configuration policy is prioritizing in the order: command-line arguments, environment variables, configuration files, and default values. This is an application design convention, not a precedence rule enforced automatically by Java. Document this order and handle missing or invalid values explicitly.

## 6. Managing Sensitive Configuration

Do not write passwords, access tokens, private keys, or credentials into source code, committed configuration files, or logs. Command-line arguments can appear in shell history, process listings, or command auditing systems, so arguments should not be used as the default channel for passing secrets.

Environment variables are convenient for passing configuration from containers, CI/CD, or deployment platforms, but they can still be exposed through diagnostic tools, process inspection permissions, or misconfigured logging. For high-value secrets, prefer a secret manager or the platform's secret provisioning mechanism; expose values to the process only for the required duration and scope.

Practical principles:

- Do not print the entire result of **System.getenv()** for debugging.
- Do not write token values, passwords, or authorization headers to logs.
- Validate the presence and format of configuration at application startup.
- Restrict read permissions on configuration and secrets following the principle of least privilege.
- Separate environment configuration from the artifact so the same build can be deployed across multiple environments.

## 7. Passing Environment Variables to Child Processes

When Java launches another program using **ProcessBuilder**, the application can configure a separate environment for the child process via **ProcessBuilder.environment()**. This map is mutable and changes apply to the spawned process without altering the current JVM's environment.

~~~java
ProcessBuilder builder = new ProcessBuilder("java", "-jar", "worker.jar");
builder.environment().put("APP_REGION", "ap-southeast-1");

Process child = builder.start();
int childExitCode = child.waitFor();
~~~

**waitFor()** waits for the child process to terminate and returns its exit code. Because the method can throw **InterruptedException**, calling code must handle interruption properly, typically by restoring the interrupt status before ending the task or propagating the failure to the management layer.

~~~java
try {
    int childExitCode = child.waitFor();
    if (childExitCode != 0) {
        System.err.println("Worker failed with exit code " + childExitCode);
    }
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Interrupted while waiting for worker", exception);
}
~~~

Use **ProcessBuilder**'s argument list to pass each parameter individually. Avoid concatenating untrusted data into a shell command string; doing so can break whitespace handling or introduce command injection vulnerabilities. If a shell is genuinely needed, specify the target shell and its escaping rules explicitly.

## 8. Exit Codes of a Java Process

An exit code is an integer returned by a process when it terminates. The standard convention is:

- **0:** the process completed successfully.
- **Non-zero:** an error or unsuccessful outcome occurred; specific meanings are defined by the application.

If the **main** method finishes normally without invoking a process termination mechanism, the default exit status is **0**. An application can request a specific status via **System.exit(int)**:

~~~java
System.exit(0);  // Success
System.exit(2);  // Example: command syntax error
~~~

This call terminates the JVM after running the shutdown sequence, including executing registered shutdown hooks. It affects the entire process, so it should only be called at the launch boundary of a command-line application. Shared libraries should not call **System.exit** themselves, because a library does not own the lifecycle of its host process.

You should separate business logic into a method that returns a status code. This makes it possible to test the logic without terminating the test JVM. The **main** class is responsible for translating that result into the process exit status.

~~~java
static int run(String[] args, Map<String, String> environment) {
    // Validate arguments and configuration, then perform the work.
    return 0;
}

public static void main(String[] args) {
    int status = run(args, System.getenv());
    if (status != 0) {
        System.exit(status);
    }
}
~~~

Codes such as **0**, **2**, or **3** in the example are a contract chosen by the application, not a standardized Java error code list. Define named constants, document their meanings, and maintain documentation so calling scripts can handle them reliably. Keep exit codes small and do not use them to convey lengthy diagnostic information; error details belong in standard error output or logs. How operating systems and shells represent exit codes may vary.

## 9. Complete CLI Example

The following example accepts a report format via the **--format** argument and an output directory via the **REPORT_OUTPUT_DIR** environment variable. The **run** method receives a configuration Map from outside so it can be tested without depending on the host machine's environment.

~~~java
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class ReportCli {
    private static final int SUCCESS = 0;
    private static final int USAGE_ERROR = 2;
    private static final int CONFIGURATION_ERROR = 3;

    private ReportCli() {
    }

    public static void main(String[] args) {
        int status = run(args, System.getenv());
        if (status != SUCCESS) {
            System.exit(status);
        }
    }

    static int run(String[] args, Map<String, String> environment) {
        if (args.length != 2 || !"--format".equals(args[0])) {
            System.err.println("Usage: report-cli --format <csv|json>");
            return USAGE_ERROR;
        }

        String format = args[1].toLowerCase(Locale.ROOT);
        if (!Set.of("csv", "json").contains(format)) {
            System.err.println("Format must be csv or json");
            return USAGE_ERROR;
        }

        String outputDirectory = environment.get("REPORT_OUTPUT_DIR");
        if (outputDirectory == null || outputDirectory.isBlank()) {
            System.err.println("REPORT_OUTPUT_DIR is required");
            return CONFIGURATION_ERROR;
        }

        System.out.printf("Preparing %s report in %s%n", format, outputDirectory);
        return SUCCESS;
    }
}
~~~

Running on a POSIX-style shell:

~~~bash
REPORT_OUTPUT_DIR=./reports java -jar report-cli.jar --format csv
echo $?
~~~

Running in PowerShell:

~~~powershell
$env:REPORT_OUTPUT_DIR = ".\reports"
java -jar report-cli.jar --format csv
$LASTEXITCODE
~~~

The last command in each example reads the Java process's exit code in the corresponding shell. If invalid arguments are passed, the program returns **2**; if the directory configuration is missing, it returns **3**; when processing succeeds and **main** exits normally, the process returns **0**.

You can test the **run** method directly:

~~~java
@Test
void returnsSuccessWhenArgumentsAndEnvironmentAreValid() {
    int status = ReportCli.run(
        new String[] {"--format", "csv"},
        Map.of("REPORT_OUTPUT_DIR", "build/reports")
    );

    assertEquals(0, status);
}
~~~

By passing simulated arguments and an environment Map, tests can cover missing parameters, unsupported formats, missing configuration variables, and valid values. Do not call **System.exit** in unit tests; assert on the return value of the handler method instead.

## 10. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| **ArrayIndexOutOfBoundsException** when reading args | Accessing an index before checking the argument count | Check **args.length** and display usage instructions |
| Configuration returns **null** | Environment variable is unset or misspelled | Verify the process environment and variable name spelling |
| Configuration value is an empty string | The platform declared the variable without assigning a value | Check both **null** and **isBlank()** for required fields |
| Reading a system property does not find an already set variable | Confusing environment variables with system properties | Use **System.getenv** for environment variables and **System.getProperty** for JVM properties |
| Script keeps running even though Java reported an error | Script did not check the exit code or overwrote the status | Check the status immediately after the Java command and propagate errors to the pipeline |
| Child process uses different configuration | Environment was not set in **ProcessBuilder** or configuration was overridden | Inspect **builder.environment()** before calling **start()** |
| Tests terminate abruptly | Code under test calls **System.exit** | Extract processing into a method returning a status code and test that method |

## 11. Command-Line Program Design Checklist

- [ ] Documentation describes syntax, required options, default values, and invocation examples.
- [ ] All arguments are validated for count, format, and value range before use.
- [ ] Environment configuration is read using the right API and reports errors when missing.
- [ ] Precedence policy across arguments, environment variables, and default configuration is documented.
- [ ] Secrets are not printed to logs or carelessly passed via command-line arguments.
- [ ] Exit codes follow a clear, stable convention and are tested.
- [ ] **System.exit** is used only at the boundary that owns process lifecycle.
- [ ] Child processes receive the exact arguments and environment required.
- [ ] Scripts and CI/CD pipelines check exit codes before proceeding to the next step.

When the three channels—arguments, environment configuration, and exit codes—are designed as a clear contract, a Java program can be invoked reliably from terminals, scripts, schedulers, containers, and CI/CD pipelines. That makes the application easier to operate, automate, and test across multiple environments.
