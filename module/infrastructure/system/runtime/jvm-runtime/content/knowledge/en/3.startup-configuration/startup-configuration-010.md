# Storing Reproducible Startup Configurations Across Environments

A Java application typically runs on developer machines, testing environments, staging, and production. If each environment starts with a different script or set of options, the very same build can run with a different heap, garbage collector, timezone, profile, or configuration path. When an incident occurs, operations teams struggle to identify which difference caused the observed behavior.

Storing reproducible startup configurations means explicitly defining the inputs that make up a run, version-controlling them, specifying which source may override another, and being able to inspect the actual configuration of a running process. The goal is for the same release artifact to start through a known process in every environment, while allowing environment-specific values to be supplied in a controlled way.

Within the JVM runtime scope, JVM options, system properties, application arguments, environment variables, configuration files, and JDK versions must each be managed explicitly. The JVM does not impose a universal precedence order across business configuration sources; the application and deployment workflow must define it.

## 1. What Makes Up a Startup Configuration?

A Java launch depends on several input groups:

| Group | Example | Role |
|---|---|---|
| Runtime version | JDK 21, specific vendor and distribution | Determines runtime behavior, options, and libraries |
| JVM options | `-Xms`, `-Xmx`, `-Xss`, `-XX:+UseG1GC` | Controls heap, stack, GC, and VM behavior |
| System properties | `-Duser.timezone=UTC`, `-Dapp.profile=prod` | Supplies key–value settings to Java code and libraries |
| Application arguments | `--port 8080`, `--config /etc/app/app.properties` | Controls how the application launches |
| Environment variables | `APP_PROFILE=prod` | Supplies configuration from shell, container, or deployment platform |
| Configuration files | `application-prod.properties` | Stores environment-specific application values |
| Deployment resources | CPU/RAM limits, working directory, volumes | Affects available resources and how the process sees files |

For example, the same JAR might be launched with:

~~~shell
java -Xms512m -Xmx2g -XX:+UseG1GC -Duser.timezone=UTC -Dapp.profile=production -jar service.jar --config /etc/service/application.properties
~~~

This command fixes certain JVM choices and supplies configuration to the application. To reproduce the run, you need to preserve how that command is constructed, the Java version, relevant configuration file contents, and values supplied by the deployment environment.

Startup configuration can be viewed as an input pipeline:

~~~mermaid
flowchart TD
    A["Source code and build artifact"] --> E["Java process"]
    B["JDK / JVM version"] --> E
    C["JVM options and system properties"] --> E
    D["Config files, env vars, application args"] --> E
    F["CPU, RAM, filesystem, working directory"] --> E
    E --> G["Observable runtime behavior"]
~~~

An identical script alone is not enough to guarantee two runs behave identically if the JDK, environment variables, container limits, or config files differ. Therefore, all influential inputs must be identified and controlled.

## 2. Separating Shared Configuration from Environment-Specific Configuration

Avoid maintaining near-duplicate copies of the entire launch command. Split configuration into two parts:

- **Shared part:** settings applied across all environments, such as how the application is loaded, verified JVM flags, timezone, or logging policies.
- **Environment-specific part:** values that vary by deployment target, such as profile, downstream service endpoints, ports, file paths, and resource limits.

Example directory layout:

~~~text
service/
├── bin/
│   └── start.sh
├── config/
│   ├── jvm.options
│   ├── application.properties
│   ├── application-dev.properties
│   ├── application-staging.properties
│   └── application-prod.properties
├── lib/
└── service.jar
~~~

The `config/jvm.options` file can store shared JVM options:

~~~text
-Xms512m
-Xmx2g
-XX:+UseG1GC
-Duser.timezone=UTC
~~~

The `config/application-prod.properties` file can hold non-secret application settings:

~~~properties
app.profile=production
app.http.port=8080
app.request-timeout=5s
app.logging.level=INFO
app.payment.endpoint=https://payments.example.internal
~~~

Values such as endpoints, ports, or timeouts must reflect the organization's real infrastructure; domain names in examples are illustrative only. Credentials should be fetched from a secret manager or a mounted secret file, never written directly into committed configuration files.

This separation lets developers review baseline configuration while operations teams supply environment-specific values without duplicating and editing the entire startup command.

## 3. Defining a Single Startup Procedure

A wrapper script standardizes the working directory, file paths, JVM options, and application entry point. Example shell script:

~~~sh
#!/usr/bin/env sh
set -eu

APP_HOME="/opt/service"
JVM_OPTIONS="$APP_HOME/config/jvm.options"
APP_CONFIG="$APP_HOME/config/application-prod.properties"
APP_JAR="$APP_HOME/service.jar"

exec java @"$JVM_OPTIONS" \
  -Dapp.profile=production \
  -jar "$APP_JAR" \
  --config "$APP_CONFIG"
~~~

In this example:

- `APP_HOME` fixes the installation location independently of whichever directory the operator invokes it from.
- `@config/jvm.options` uses the Java launcher's argument file syntax to load multiple options from one file.
- `-Dapp.profile=production` sets a system property at startup.
- `--config` is an application-defined argument.
- `exec` replaces the shell process with the Java process so termination signals from the OS or container are delivered more directly to the application process.

The Java launcher supports argument files with `@filename` syntax. This file can hold launcher/JVM options, keeping launch commands shorter and easier to review. Quoting syntax inside argument files follows specific Java launcher rules; check the documentation for your JDK if paths or values contain spaces, quotes, or special characters.

Do not assume every environment uses a POSIX shell. On Windows, provide an equivalent PowerShell or batch wrapper, ensuring the wrappers pass the same set of options and arguments. Test the actual command on each deployment platform.

### 3.1. Distinguishing Option Files from the `JAVA_OPTS` Variable

A variable like `JAVA_OPTS` is typically a convention defined by deployment scripts. The `java` command does not read this variable automatically.

For example, a script might expand that variable:

~~~sh
JAVA_OPTS="-Xms512m -Xmx2g"
exec java $JAVA_OPTS -jar "$APP_JAR"
~~~

Word splitting of the string into arguments depends on the shell and quoting rules. When values contain spaces or special characters, careless expansion can corrupt argument boundaries. Argument files are generally easier to manage for a static set of options.

Additionally, some environments involve variables recognized by the JDK/JVM:

| Variable | Role | Note |
|---|---|---|
| `JDK_JAVA_OPTIONS` | JDK 9+ launcher prepends variable contents to launcher command line | Use for supported launcher/JVM options; launcher may print a notice when set |
| `JAVA_TOOL_OPTIONS` | Read by the JVM at VM creation, also useful for processes creating a JVM via API | Not a replacement for all launcher options |
| `_JAVA_OPTIONS` | Variable recognized by some HotSpot implementations | Not a cross-JVM standard interface; avoid relying on it when portability is needed |
| `JAVA_OPTS` | Convention commonly used by wrapper scripts or deployment tools | Has no effect if the script does not read it |

If a machine has an argument file, launch scripts, and JVM environment variables together, options can come from multiple places. When debugging, inspect all sources rather than only `jvm.options`.

## 4. Explicitly Defining Application Configuration Precedence

A value such as the HTTP port may appear in defaults, profile files, environment variables, system properties, and command-line arguments. Java imposes no precedence order across these business sources. The application must define an order and enforce it consistently.

One convention you can use:

~~~text
Default value in application
        ↓
Shared configuration file
        ↓
Profile-specific configuration file
        ↓
Environment variable
        ↓
System property
        ↓
Command-line argument
        ↓
Validated value
~~~

This rule is simply a design choice. Frameworks may follow different rules, so document your application's actual policy. When using an existing framework, rely on the property source order documented by that framework.

Example where an application reads sources explicitly:

~~~java
public final class StartupConfig {
    private StartupConfig() {}

    public static String resolveProfile(String[] args) {
        String fromArgs = findOption(args, "--profile");
        if (fromArgs != null) {
            return fromArgs;
        }

        String fromProperty = System.getProperty("app.profile");
        if (fromProperty != null && !fromProperty.isBlank()) {
            return fromProperty;
        }

        String fromEnvironment = System.getenv("APP_PROFILE");
        if (fromEnvironment != null && !fromEnvironment.isBlank()) {
            return fromEnvironment;
        }

        return "local";
    }

    private static String findOption(String[] args, String option) {
        for (int i = 0; i < args.length; i++) {
            if (option.equals(args[i]) && i + 1 < args.length) {
                return args[i + 1];
            }
        }
        return null;
    }
}
~~~

This snippet illustrates a simple precedence order: command-line argument, system property, environment variable, then default. A production application must also validate duplicate arguments, missing values, invalid values, and unrecognized options.

Avoid having multiple ways to write the same setting without a resolution rule. For example, if `APP_PROFILE=staging` yet `-Dapp.profile=production`, startup logs should state the final active profile and which source supplied it.

## 5. Managing Profiles and Environment-Specific Config Files

Profiles select a set of application configurations. Profile names are an application or framework convention, not a special JVM option.

Example:

~~~shell
java -Dapp.profile=staging -jar service.jar --config config/application.properties
~~~

The application can load the shared file first and then the profile-specific file:

~~~text
config/
├── application.properties
├── application-dev.properties
├── application-staging.properties
└── application-prod.properties
~~~

The shared file holds safe defaults that can be shared. Profile files override values permitted to vary. Avoid duplicating the entire shared file into each profile, as copies easily drift apart over time.

A sound deployment workflow must define:

1. Default profile when no value is supplied.
2. Valid profile names and behavior when an invalid name is supplied.
3. Which files are loaded for each profile.
4. Precedence order between shared files and environment-specific files.
5. Which values may be overridden via environment, system properties, or command line.
6. How required settings are validated before opening ports or accepting traffic.

If a required endpoint is missing or a port is invalid, the application should fail fast with a clear message at startup. A process that starts successfully using wrong settings is usually harder to detect than one that fails early.

## 6. Standardizing Factors That Affect Consistency

Several environmental differences can change Java behavior even when option files are identical.

### 6.1. JDK Version and Vendor

The same `-XX` flag can have different defaults, be removed, or be unsupported on another runtime. Clearly specify:

- Required JDK version, such as major version and tested update level.
- JVM vendor and distribution.
- CPU architecture and OS if they affect artifacts or native libraries.
- Specified runtime installation method or container image.

In CI and production, use the same tested runtime line. For containers, pin a specific version tag; if the workflow demands strict reproducibility, pin the image digest as well. Generic tags like `latest` allow image contents to drift over time.

### 6.2. Heap and Container Limits

Two common memory configuration approaches:

~~~shell
# Fixed heap capacity
-Xms512m
-Xmx2g
~~~

~~~shell
# Size heap as a percentage of JVM-recognized memory
-XX:MaxRAMPercentage=70
~~~

These are two strategies to choose intentionally. When `-Xmx` is set, the maximum heap limit is specified directly; `MaxRAMPercentage` is typically useful when you want the heap to scale with the available memory recognized by the JVM, such as inside containers. Do not assume this percentage is computed against total host physical RAM.

Heap is not the entire memory footprint of the process. Metaspace, code cache, thread stacks, direct buffers, native libraries, and other allocations also consume RAM. Therefore, setting `-Xmx` equal to the entire container memory limit can cause the OS to kill the process for exceeding limits.

Standardize deployment CPU/RAM limits and verify whether the JVM recognizes container resource limits. For each environment, record both the container memory limit and the heap configuration so differences can be explained.

### 6.3. Locale, Timezone, and Encoding

Environment settings can alter date/time formatting, numbers, text, and how the application processes data.

You can set the timezone explicitly:

~~~shell
-Duser.timezone=UTC
~~~

If the application requires a fixed locale, specify related properties such as `user.language` and `user.country`, and test on the target JDK. For encoding, default behavior varies across JDK versions and environments; JDK 18 and later default to UTF-8 per JEP 400. If you need to set `file.encoding` explicitly, verify the target runtime supports that behavior and test the actual APIs and libraries in use.

### 6.4. Working Directory and Paths

Relative paths depend on the process's working directory. A command run from the project directory might succeed, whereas a service manager or container runs from a different directory.

Prefer absolute paths for critical configuration files, or set the working directory explicitly in the wrapper/deployment manifest. Log `user.dir` when investigating incidents. Verify file read permissions, log directory write permissions, and volume mounts in each environment.

## 7. Managing Secrets and Sensitive Data

Reproducibility does not mean putting every value into a version-controlled file. Passwords, tokens, private keys, and credentials must be supplied via a secret management mechanism suited to the platform.

Do not place secrets directly in:

- `-Dpassword=...` or `-Dtoken=...`.
- Command-line arguments like `--password ...`.
- `.env` files or configuration files committed to a repository.
- Startup logs, `jcmd VM.system_properties` output, or public diagnostic reports.

Command lines and system properties can be observed by users with process inspection permissions or captured in logs. Environment variables can also be exposed via admin tools and deployment configs. Use a secret manager, platform credential injection, or secret files mounted with restricted permissions.

Repositories may store template files:

~~~text
APP_PROFILE=staging
APP_HTTP_PORT=8080
APP_CREDENTIAL_FILE=/run/secrets/service-credential
~~~

Template files list only variable names and non-sensitive examples. Actual secret values are provisioned outside the repository. The application must validate that the secret file exists, has appropriate read permissions, and never prints secret contents to logs.

## 8. Recording Effective Configuration at Startup

To reproduce incidents, you need to know the exact configuration the process actually ran with. You can emit a safe startup summary containing:

- Java version and runtime vendor.
- Application name, build version, or commit hash.
- Selected profile and the source that provided it.
- Paths of loaded configuration files, ideally with checksums or artifact versions.
- Non-sensitive settings such as port, timezone, and timeout limits.
- Maximum heap, collector, and key runtime flags.
- Deployment environment CPU/RAM limits.

Example reading runtime details in Java:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

public final class StartupReport {
    public static void print() {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("java.home=" + System.getProperty("java.home"));
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println("app.profile=" + System.getProperty("app.profile"));
        System.out.println("jvm.input.arguments=" + runtime.getInputArguments());
    }
}
~~~

This is a simple example. In production, avoid printing all system properties or all JVM arguments if they could contain secrets. Filter using an allowlist of permitted keys. Recording configuration source and file version is often safer and more useful than dumping raw contents.

## 9. Verifying Effective Configuration with JDK Tools

When a process behaves differently from repository configuration, inspect the live running process.

~~~shell
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

- `VM.command_line` displays the VM command line reported.
- `VM.flags` displays current VM flags reported by HotSpot.
- `VM.system_properties` lists current system properties.

Inside the application, `RuntimeMXBean.getInputArguments()` shows arguments passed to the VM. `System.getenv("APP_PROFILE")` reads the environment value inherited by the process. The `args` array in `main` shows application arguments. These three sources should be checked separately.

To compare two environments, build a comparison table:

| Item | Development | Production | Needs Verification |
|---|---|---|---|
| JDK vendor/version | Actual value | Actual value | Matches tested runtime? |
| JVM options | Actual value | Actual value | Which differences are intentional? |
| System properties | Filtered values | Filtered values | Which properties affect behavior? |
| Application args | Filtered list | Filtered list | Same syntax and parser? |
| Profile/config file | Name and checksum | Name and checksum | Correct file per environment? |
| CPU/RAM limit | Actual limit | Actual limit | Affects heap and threads? |
| Working directory | Path | Path | Are relative paths stable? |

You do not need to force every value to be identical. What matters is distinguishing intentional differences (e.g., production endpoints or resource caps) from accidental differences (e.g., a different JDK version or a missing required flag).

## 10. Workflow to Create a Reproducible Startup

You can apply the following workflow to a Java service:

1. **Lock the runtime:** specify JDK vendor, version, architecture, and runtime distribution.
2. **Inventory inputs:** identify JVM options, system properties, application arguments, environment variables, configuration files, and container resources.
3. **Separate shared and environment-specific parts:** put only justified differences into separate profiles or manifests.
4. **Define precedence:** document which source wins when the same key appears in multiple places.
5. **Create a standard wrapper or manifest:** centralize how Java is invoked, paths, and application entry point.
6. **Validate early:** check profile, files, required values, permissions, and resource limits before accepting traffic.
7. **Emit a safe startup summary:** record runtime, build, profile, config files, and non-sensitive settings.
8. **Cross-check across environments:** use JDK tools and deployment manifests to confirm the process actually receives the right configuration.

Treat configuration changes like source code changes: assign an owner, document the rationale, test in a suitable environment, and preserve rollback capability. When an incident occurs, retain the manifest and startup summary of the failing run to compare against a healthy run.

## 11. Takeaways

- A Java run depends on JDK, JVM options, system properties, application arguments, environment variables, configuration files, and deployment resources.
- Keep shared configuration in the repository or argument files; supply environment-specific values via profiles and controlled deployment mechanisms.
- `JAVA_OPTS` is usually a script convention; the Java launcher does not read it automatically. `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS` have their own mechanisms, so inspect actual option sources.
- The application must define configuration precedence. The JVM imposes no universal precedence among files, environment variables, system properties, and command-line arguments.
- Pin the JDK, container image, and required resource limits to minimize drift between runs.
- Never commit secrets or place secrets in command lines, system properties, or startup logs.
- Use startup summaries, `RuntimeMXBean`, and `jcmd` to verify a process's effective configuration.

When a service runs differently between development, staging, and production, compare observable startup inputs first: runtime, JVM flags, system properties, application arguments, environment, config files, and resource limits. When these inputs are systematically stored and verified, teams can reproduce runs and explain runtime differences with concrete evidence.
