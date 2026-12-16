# Environment Variables, Configuration Files, and Startup Arguments

A program often needs values that vary by environment or by run: network ports, dependent service addresses, logging levels, data storage paths, connection limits, or operating modes. If these values are hardcoded into source code, each environment may require a separate build and operational changes become difficult to control.

Three common ways to pass configuration are **environment variables**, **configuration files**, and **startup arguments**. Each provides inputs to the program, but suits different data shapes and lifecycles. Good design defines which source is authoritative, how values are combined, how they are validated, how secrets are protected, and when changes take effect.

In declarative programming, configuration is part of describing desired behavior: operators select properties such as ports, connection counts, or run modes; the program reads them and acts according to a defined contract. However, an application configuration file does not automatically constitute a controller-driven desired-state system. It is merely program input unless another component continuously reconciles and adjusts state.

## 1. Why Separate Configuration from Source Code?

Suppose a Java service needs to connect to a database. On a developer machine, it uses a local database; in testing, a test database; in production, a dedicated endpoint and credentials.

If hardcoded:

~~~java
String jdbcUrl = "jdbc:postgresql://localhost:5432/app";
String username = "app_user";
String password = "dev-password";
~~~

then source code is tightly coupled to a single environment. Deploying elsewhere forces developers to edit code or maintain separate build branches. This easily leaks secrets and causes divergence between builds.

Instead, the program can accept external configuration:

~~~java
String jdbcUrl = System.getenv("APP_DB_URL");
String username = System.getenv("APP_DB_USERNAME");
String password = System.getenv("APP_DB_PASSWORD");
~~~

The source code keeps the same logic while values are supplied at runtime. The same artifact can be deployed across multiple environments with appropriate configuration.

Separating configuration helps:

- Use the same build artifact across multiple environments.
- Change ports, endpoints, and limits without recompiling the application.
- Manage configuration with review workflows and version control.
- Separate code development permissions from deployment configuration permissions.
- Test different configuration combinations.
- Keep passwords and tokens out of repositories.

Not everything belongs in configuration. Business logic, algorithms, and core processing rules belong in source code; environment-dependent or operational values usually belong in configuration.

## 2. Three Common Configuration Channels

| Channel | Passing mechanism | Best suited for | Points of attention |
|---|---|---|---|
| Environment variables | Name/value pairs in the process environment | Endpoints, run modes, deployment flags, secret references | Usually strings; process receives values at launch time |
| Configuration files | JSON, YAML, TOML, properties, or custom format | Structured settings, lists, nested groups | Requires path management, read permissions, schemas, and reload handling |
| Startup arguments | Command-line arguments or system properties | Single-run overrides, diagnostic modes, operational flags | May appear in shell history or process listings |

The three channels are not mutually exclusive. An application can read defaults from a file, receive endpoints from environment variables, and allow command-line flags to override a value for a specific run.

What matters is that the application defines clear rules when the same property appears in multiple places.

## 3. Environment Variables

An environment variable is a name/value pair that a process receives from the environment in which it is launched. The operating system and shell provide mechanisms for processes to read these values.

On Linux or macOS:

~~~bash
export APP_ENV=staging
export APP_HTTP_PORT=8080
export APP_LOG_LEVEL=INFO
java -jar app.jar
~~~

On PowerShell:

~~~powershell
$env:APP_ENV = "staging"
$env:APP_HTTP_PORT = "8080"
$env:APP_LOG_LEVEL = "INFO"
java -jar app.jar
~~~

A Java application can read them with:

~~~java
String environment = System.getenv("APP_ENV");
String portText = System.getenv("APP_HTTP_PORT");
String logLevel = System.getenv("APP_LOG_LEVEL");
~~~

### 3.1. Characteristics of environment variables

- Variable names are usually uppercase with underscores separating words.
- Values are passed as strings; the application must parse them into target types.
- Child processes typically inherit the parent process environment when spawned, unless modified or filtered.
- Changing a variable in a shell after the application has started does not automatically update the running process's environment.
- Variable scope and configuration methods depend on the OS, shell, container runtime, or deployment platform.

For example, if an application started with `APP_HTTP_PORT=8080`, running `export APP_HTTP_PORT=9090` in another terminal does not change the value the running process received. For a running process to pick up a new value, a restart or a dedicated application-supported reload mechanism is usually required.

### 3.2. Naming conventions

Use a dedicated prefix to prevent collisions:

~~~text
APP_HTTP_PORT
APP_DB_URL
APP_DB_POOL_SIZE
APP_FEATURE_NEW_CHECKOUT
~~~

Names should reflect meaning and follow a consistent convention. Avoid overly generic names like `PORT`, `DEBUG`, or `URL` when processes run in shared multi-application environments.

### 3.3. Empty values, missing variables, and defaults

Three states can carry distinct meanings:

1. Variable does not exist.
2. Variable exists with an empty string.
3. Variable exists with a concrete value.

Example:

~~~java
String raw = System.getenv("APP_LOG_LEVEL");

if (raw == null) {
    // Not provided.
} else if (raw.isBlank()) {
    // Provided, but empty/blank.
} else {
    // Has a value to parse.
}
~~~

Do not automatically treat empty strings as defaults if doing so could mask configuration errors. Explicitly define which fields allow empty values and which require non-empty values.

`String.isBlank()` has been available since Java 11. For Java 8 projects, `raw.trim().isEmpty()` can be used if whitespace rules match `trim()`; if full Unicode whitespace handling is needed, use a dedicated normalization helper.

## 4. Configuration Files

Configuration files group related values into a structured document. They fit well when an application has multiple setting groups, nested structures, lists, or profiles.

YAML example:

~~~yaml
application:
  name: order-service
  environment: staging

http:
  host: 0.0.0.0
  port: 8080
  request-timeout-ms: 3000

database:
  url: jdbc:postgresql://db.internal:5432/orders
  pool:
    minimum-size: 2
    maximum-size: 12

logging:
  level: INFO
~~~

JSON example for part of the structure above:

~~~json
{
  "application": {
    "name": "order-service",
    "environment": "staging"
  },
  "http": {
    "host": "0.0.0.0",
    "port": 8080
  },
  "logging": {
    "level": "INFO"
  }
}
~~~

Common formats:

| Format | Characteristics | Typical fit |
|---|---|---|
| Properties | Flat, simple, familiar in Java | Shallow settings or traditional Java apps |
| YAML | Human-readable, supports nesting and lists | Service configuration, manifests, profiles |
| JSON | Clear structure, wide parser ecosystem | APIs, tool-to-tool interchange config |
| TOML | Explicit sections and relatively clear data types | Application and tool configuration |

No format makes configuration safe or valid by itself. Safety depends on the parser, schema, access controls, value handling, and deployment pipeline.

### 4.1. Configuration file paths

The application must clearly define how files are located:

- Absolute path provided by the deployment environment.
- Relative path from the working directory.
- Default path in a standard configuration directory.
- File mounted from a secret/config store or volume.

Relative paths can fail when the application is launched from a different working directory. If path resolution matters, pass an explicit path or normalize against a known base directory.

Do not assume configuration files always sit next to the JAR file. When packaged in containers, the file location may be an independent mount path.

### 4.2. Single file or multiple files?

Files can be split by responsibility:

~~~text
config/
  application.yaml
  logging.yaml
  features.yaml
~~~

Splitting files helps per-team permissions and reviews, but increases the number of sources to read and combination rules to manage. If a property can appear in multiple files, define load order and duplicate-key handling.

## 5. Startup Arguments

Startup arguments (startup parameters or command-line arguments) are passed when spawning a process. They are useful for single-run overrides or enabling special modes.

Example:

~~~bash
java -jar app.jar --http.port=9090 --logging.level=DEBUG
~~~

A plain Java program receives arguments through `main`'s `args` parameter:

~~~java
public final class Main {
    public static void main(String[] args) {
        for (String arg : args) {
            System.out.println(arg);
        }
    }
}
~~~

The application needs an argument parser to turn strings like `--http.port=9090` into names and values. Syntax such as `--key=value`, `--key value`, boolean flags, and handling repeated arguments are application or framework conventions, not mandatory Java standards.

### 5.1. Distinguishing JVM arguments from application arguments

When running Java, arguments can be passed both to the JVM itself and to the application:

~~~bash
java -Xms256m -Xmx1g -Dapp.mode=staging -jar app.jar --http.port=9090
~~~

- `-Xms256m` and `-Xmx1g` are JVM options setting initial and maximum heap sizes.
- `-Dapp.mode=staging` creates a JVM system property.
- `--http.port=9090` is an application argument after the JAR name; `main(String[] args)` receives it.

Position of `-D` matters: it must sit in the JVM options section before `-jar` or the main class name. Arguments after `-jar app.jar` are passed to the application.

Java reads these two sources via different APIs:

~~~java
String mode = System.getProperty("app.mode");
String port = System.getenv("APP_HTTP_PORT");
~~~

Application arguments reside in `args` or are parsed by a framework. Do not confuse system properties with environment variables: they have different setup mechanisms, scopes, and inheritance behavior.

### 5.2. When to use command-line arguments?

Appropriate when:

- Running a one-off task with inputs differing from defaults.
- Overriding a port or profile at startup.
- Enabling check, migration, or report-export modes.
- Invoking a CLI tool from a shell or pipeline needing a clear interface.

Avoid passing large nested configuration structures or long-lived secrets on the command line. Command lines may be captured in shell history, pipeline logs, or process lists depending on OS and permissions.

## 6. Precedence Order When Multiple Sources Provide Values

A property can appear in default files, environment-specific files, environment variables, and command-line arguments. Without a precedence rule, outcomes become unpredictable.

A common convention is:

\[
\text{CLI} > \text{Environment} > \text{External file} > \text{Packaged defaults}
\]

This means command-line arguments override environment variables; environment variables override external files; and external files override defaults packaged inside the application.

This is only an example policy, not a universal framework rule. Some systems load profile files after the main file, some rank system properties above environment variables, and some allow ordered file imports. Check framework docs or define an explicit contract.

### 6.1. Example of the same key across multiple sources

Suppose property `http.port` has the following values:

| Source | Value |
|---|---:|
| Application default | 8080 |
| `application-staging.yaml` file | 8081 |
| `APP_HTTP_PORT` variable | 8082 |
| `--http.port=9090` flag | 9090 |

Under the `CLI > Environment > File > Default` policy, the final result is `9090`. Without the CLI flag, the result is `8082`; without the environment variable, it is `8081`.

### 6.2. Distinguishing missing values from empty overrides

Suppose a file contains:

~~~yaml
database:
  schema: orders
~~~

If environment variable `APP_DATABASE_SCHEMA` does not exist, the application can use `orders`. If the variable exists but is empty, it might be a misconfiguration or an intentional request to clear the value. Never let this behavior hinge on ambiguous truthy checks.

For each key, define:

- Which default applies when the key is missing?
- Is `null` allowed?
- Does an empty string differ from absence?
- Can lists or maps be partially overridden?
- Are invalid values rejected or ignored?

### 6.3. Merging nested structures

When two files define the same nested object, they can merge by key or replace the entire object. These two policies produce different results.

Example default file:

~~~yaml
database:
  pool:
    minimum-size: 2
    maximum-size: 12
~~~

Environment file:

~~~yaml
database:
  pool:
    maximum-size: 20
~~~

With deep merge, the result is `minimum-size = 2` and `maximum-size = 20`. If the whole `pool` object is replaced, `minimum-size` may disappear or revert to parser defaults. Know your tool's merge policy and test it.

## 7. Configuration in Java

Java provides foundational APIs to read environment variables, system properties, and application arguments:

~~~java
public final class AppConfig {
    private final int httpPort;
    private final String environment;

    public AppConfig(int httpPort, String environment) {
        this.httpPort = httpPort;
        this.environment = environment;
    }

    public int httpPort() {
        return httpPort;
    }

    public String environment() {
        return environment;
    }

    public static AppConfig load() {
        String portText = System.getenv("APP_HTTP_PORT");
        if (portText == null) {
            portText = System.getProperty("app.http.port", "8080");
        }

        int port = Integer.parseInt(portText);
        String environment =
            System.getenv().getOrDefault("APP_ENV", "local");

        return new AppConfig(port, environment);
    }
}
~~~

This example illustrates reading environment variables and system properties. It does not yet read configuration files or CLI arguments; production applications need an argument parser or framework to handle those sources and apply published precedence.

A simple CLI parser for `--key=value` syntax might look like:

~~~java
static String findOption(String[] args, String name) {
    String prefix = "--" + name + "=";
    for (String arg : args) {
        if (arg.startsWith(prefix)) {
            return arg.substring(prefix.length());
        }
    }
    return null;
}
~~~

Combined:

~~~java
static String resolveHttpPort(String[] args) {
    String cli = findOption(args, "http.port");
    if (cli != null) {
        return cli;
    }

    String env = System.getenv("APP_HTTP_PORT");
    if (env != null) {
        return env;
    }

    return System.getProperty("app.http.port", "8080");
}
~~~

This remains a simplified example. Real applications should handle repeated arguments, empty values, invalid syntax, and contextual error messages. If using configuration files, place files at their proper position in the defined precedence order.

## 8. Type Conversion and Configuration Validation

Environment variables and command-line arguments usually arrive as strings. The program must convert them to appropriate types:

| Target type | Example input | Required checks |
|---|---|---|
| Integer | `8080` | Parse integer and check bounds |
| Boolean | `true` | Accept only specified value set |
| Duration | `3000ms`, `3s` | Units, sign, and bounds |
| Enum | `INFO` | Value must belong to allowed list |
| URL | `https://api.example.test` | Scheme, host, and syntax |
| List | `a,b,c` | Splitting rules and empty element handling |

Avoid `Boolean.parseBoolean` if you want to reject values other than `true` and `false`, because it returns `false` for any non-`"true"` string. For critical configuration, parse strictly:

~~~java
static boolean parseStrictBoolean(String value) {
    if ("true".equalsIgnoreCase(value)) {
        return true;
    }
    if ("false".equalsIgnoreCase(value)) {
        return false;
    }
    throw new IllegalArgumentException(
        "Boolean value must be true or false"
    );
}
~~~

### 8.1. Fail fast on invalid configuration

Suppose the HTTP port must lie between 1 and 65535:

~~~java
static int parsePort(String value) {
    final int port;
    try {
        port = Integer.parseInt(value);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "APP_HTTP_PORT must be an integer", ex
        );
    }

    if (port < 1 || port > 65535) {
        throw new IllegalArgumentException(
            "APP_HTTP_PORT must be in range 1..65535"
        );
    }
    return port;
}
~~~

Fail fast means detecting and reporting invalid configuration early, usually right at application startup. This is far better than letting the application run for a while and fail on the first user request.

### 8.2. Validating relationships across multiple keys

Not every rule checks a single value in isolation. Examples:

- `minimum-pool-size` must not exceed `maximum-pool-size`.
- Connection timeout must be non-negative and not exceed total request timeout.
- If TLS is enabled, valid certificate and private key must be provided.
- If a new feature is enabled, its dependent endpoint must be configured.

These can be checked once all values are read:

~~~java
if (minPoolSize < 0 || maxPoolSize < 1
        || minPoolSize > maxPoolSize) {
    throw new IllegalArgumentException(
        "Invalid connection pool bounds"
    );
}
~~~

Configuration validation is part of the application contract and should not be left entirely for operators to guess.

## 9. Default Values and Environment Profiles

Defaults allow applications to run when deployers do not specify every key. However, defaults should only be used for safe, stable values.

Examples:

- Log level can default to `INFO`.
- HTTP port can have a platform-appropriate default.
- Database passwords should not have shared defaults in production.
- TLS should not silently disable itself when a certificate is missing if policy requires secure connections.

Environment profiles typically group values appropriate for local, test, staging, or production:

~~~text
application.yaml
application-local.yaml
application-test.yaml
application-staging.yaml
application-prod.yaml
~~~

The base file holds defaults; profiles hold differences. However, profiles should not store long-lived secrets in repositories.

Environment names are configuration data. Avoid having source code branch business logic off hardcoded environment names in ways that are hard to control. Prefer passing explicit properties such as endpoints, timeouts, and feature flags.

## 10. Configuration and Secrets

Not all configuration values share the same sensitivity level.

**Regular configuration** may include ports, log levels, environment names, request limits, and feature flags.

**Secrets** may include passwords, API tokens, private keys, certificate keys, or database credentials.

Avoid:

- Committing secrets to Git alongside YAML or properties files.
- Passing secrets via command-line arguments where they may appear in shell history or process lists.
- Writing secrets to logs when dumping full configuration at startup.
- Baking secrets into Docker images or build artifacts.
- Granting read permissions on secret files to all machine users.

Better management approaches:

- Platform or organizational secret managers.
- Secrets mounted as files with restricted permissions.
- Workload identity or short-lived credentials where supported by the platform.
- Environment variables injected from a secret store where appropriate, with access control and observability safeguards.

Environment variables are not inherently safe places to store secrets. Exposure risk depends on the OS, container runtime, diagnostic tools, user permissions, and application logging. Choose mechanisms based on your threat model and deployment policy.

### 10.1. Do not log the entire configuration

At startup, applications often log configuration to aid troubleshooting. Classify fields:

~~~text
Safe to log:
  http.port
  logging.level
  application.environment

Must mask or omit:
  database.password
  api.token
  tls.private-key
~~~

One approach is marking sensitive fields in the configuration schema and using a logger that masks values. Do not rely on simple top-level key names if secrets can be nested inside objects or lists.

## 11. Configuration in Containers and Orchestration Platforms

Containers decouple artifacts from deployment configuration. The same image can run across environments using different environment variables, mounted files, or arguments.

Docker example:

~~~bash
docker run --rm \
  -e APP_ENV=staging \
  -e APP_HTTP_PORT=8080 \
  --mount type=bind,src="$PWD/config",dst=/app/config,readonly \
  my-service:2.4
~~~

In this example, the image holds the program; environment variables and the config directory are supplied at runtime. Mounting `readonly` prevents the container from modifying host configuration files.

In Kubernetes, `ConfigMap` is typically used for non-secret configuration; `Secret` is for sensitive data, though it still requires RBAC, encryption at rest, and cluster-appropriate access controls. Values inside a `Secret` are Base64-encoded for manifest representation; Base64 is not security encryption. To protect data stored in etcd, the cluster must enable encryption at rest and restrict `Secret` read permissions.

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-config
data:
  APP_ENV: "staging"
  APP_HTTP_PORT: "8080"
~~~

Pods can reference these keys via `envFrom` or `env`. When configuration is injected as environment variables, containers receive values at launch; updating a `ConfigMap` does not automatically alter environment variables in a running process. Typically a new Pod or dedicated reload mechanism is required.

With volume mounts, files may update according to platform mechanics, yet the application must still re-read the files and handle changes. An updated file on the filesystem does not mean in-memory configuration has changed.

## 12. Changing Configuration While the Application Is Running

There are two configuration categories by lifecycle:

- **Startup-only:** read only at startup, such as listening ports, thread pool sizing, or connection providers.
- **Reloadable:** can be reloaded when files change or via a reload signal/API, such as log levels or certain feature flags.

Do not assume every key can be reloaded. Changing a port may require closing and reopening sockets; changing a database URL may require creating a new connection pool; changing a certificate may require swapping the TLS context.

A safe reload workflow may include:

1. Read the new configuration version.
2. Parse and validate the entire configuration.
3. Build any required new components without replacing running ones yet.
4. Once all steps succeed, switch to the new configuration consistently.
5. Close old resources after active requests finish using them.
6. If validation or initialization fails, keep the old configuration and report errors.

Never update interdependent fields piecemeal. Changing only a database URL without its corresponding credentials can leave the application in a half-old, half-new state.

## 13. Immutable Configuration and Reproducibility

A useful principle is treating each deployment's configuration as a traceable version:

- Source code and artifacts are versioned.
- Non-secret config files are reviewed and version-controlled.
- Secrets are referenced by identifier or version.
- Startup arguments are recorded in manifests or pipelines.
- Effective configuration is recorded with secrets masked.

That way, when a deployment fails, operations teams can identify exactly which artifact ran with which configuration.

Do not log full effective configuration containing plaintext secrets. Record hashes, version IDs, or non-sensitive fields to support reproducibility.

## 14. Configuration and Feature Flags

A feature flag is a form of configuration controlling whether a behavior is enabled or disabled:

~~~yaml
features:
  new-checkout: false
  recommendation-v2: true
~~~

Feature flags are useful for gradual rollouts, experimentation, or quickly disabling a feature during incidents. However, their lifecycle must be managed:

- Who has permission to toggle a flag?
- Can the flag change at runtime or only at startup?
- Is an audit trail of changes required?
- When should obsolete flags be removed?
- What is the fallback value if the flag service is unreachable?

If every code branch accumulates legacy flags, configuration creates an unmanageable explosion of test combinations. Flags should have owners, expiration dates, or retirement criteria.

## 15. Configuration Schemas and Versioning

As applications evolve, configuration changes too. A new version may:

- Add keys.
- Rename keys.
- Change data types.
- Change defaults.
- Remove legacy keys.
- Change how values are interpreted.

A schema version can be declared:

~~~yaml
config-version: 2
http:
  port: 8080
~~~

The application checks the version and migrates configuration or fails with an error if unsupported. Never silently reinterpret an old configuration under new semantics when behavior might change.

A good schema specifies:

- Key names and data types.
- Required and optional fields.
- Default values.
- Value ranges and cross-field rules.
- Sensitive fields.
- Policy for unrecognized keys.
- Versioning and compatibility.

For production environments, rejecting typos in critical keys is generally safer than silently ignoring them. For instance, `http.potr` could cause the application to use the default port while operators believe they changed it.

## 16. Testing Configuration

Configuration must be tested as part of the program.

### 16.1. Testing defaults

Launch the application without environment variables, external files, or override flags. Verify defaults have valid values and contain no shared credentials.

### 16.2. Testing precedence

Set the same key across multiple sources with different values. Verify the higher-priority source wins according to the contract.

### 16.3. Testing invalid values

Test:

- Port is a non-numeric string.
- Boolean is `"yes"` if only `true`/`false` are allowed.
- URL missing scheme.
- Pool minimum greater than maximum.
- File missing required key.
- Unrecognized key.

Verify the application reports clear errors and refuses to start in a dangerous state.

### 16.4. Testing secrets

Ensure logs, exceptions, diagnostic endpoints, and error messages never expose passwords or tokens. Verify file permissions and read permissions on state/config stores.

### 16.5. Testing reload

Change both a reloadable key and a startup-only key. Verify the reloadable key applies cleanly while the startup-only key requires restart or rejects hot changes.

## 17. Observing Effective Configuration

When an application misbehaves, we need to know which values it is actually using. However, observability must never leak secrets.

Provide an internal endpoint or diagnostic command returning only:

- Environment name.
- Configuration schema version.
- Source that supplied each key (default, file, environment, CLI).
- Non-sensitive values.
- Validation status.
- Timestamp of the most recent configuration load.

Example:

~~~text
http.port             = 8080  (source: environment)
logging.level         = INFO  (source: file)
database.pool.max     = 12    (source: default)
database.password     = ****  (source: secret store)
~~~

Knowing the source of each value helps diagnose precedence. If an application logs only final values, operators struggle to see why a configuration file was overridden.

Diagnostic endpoints must restrict access and avoid returning secret values, tokens, or unnecessary sensitive internal paths.

## 18. Common Configuration Design Mistakes

**Putting environment-specific values in source code.** Every environment needs its own build and risks unintended divergence.

**Leaving precedence undefined.** The same key appears in multiple sources, making outcomes depend on unpredictable load order.

**Confusing environment variables with system properties.** `System.getenv` and `System.getProperty` read distinct sources with different passing mechanisms.

**Passing secrets in CLI flags or logs.** Shell history, process listings, pipeline logs, or diagnostic tools can leak sensitive data.

**Treating all values as valid strings.** Values need type parsing, bounds checking, and cross-field rules.

**Ignoring unrecognized keys.** Typos can leave the application running on unexpected defaults.

**Assuming file changes trigger automatic reload.** Applications must explicitly re-read files and swap configuration safely.

**Using dangerous defaults.** For example, falling back to weak credentials or disabling TLS when a secret is missing.

**Allowing multiple systems to own the same property.** Pipelines, scripts, controllers, and operators can overwrite each other.

**Failing to track effective configuration provenance.** When incidents occur, it is hard to determine which source supplied a value.

## 19. Process for Designing a Service's Configuration

Use the following workflow:

1. List properties that can vary by environment or operation.
2. Classify properties as regular, sensitive, startup-only, and reloadable.
3. Choose appropriate channels: files, environment, CLI, or secret manager.
4. Establish consistent key naming and define a schema.
5. Specify defaults, required values, and precedence.
6. Parse and validate types, ranges, and relationships across keys.
7. Define behavior for missing files, missing secrets, and unknown keys.
8. Design reload or restart requirements according to each key's lifecycle.
9. Record effective configuration sources and versions without exposing secrets.
10. Test defaults, precedence, invalid values, secrets, and runtime changes.

## 20. Conclusion

Environment variables, configuration files, and startup arguments are three common channels for supplying operational data to programs. Environment variables work well for process-bound and deployment-environment settings; files fit multi-key structured settings; command-line arguments suit intentional single-run overrides. In Java, distinguish environment variables, JVM system properties, and application arguments.

A reliable configuration design defines precedence, defaults, data types, validation, secret protection, and reload lifecycles. When configuration is treated as an input contract with a clear schema, versioning, and provenance, a single artifact can run consistently across environments, remain easy to test, and be straightforward to investigate when failures occur.
