# Environment Variables

In a configuration DSL, an **environment variable** is a text value supplied to a process when an application launches or when configuration is loaded. Environment variables typically carry information that varies across machines, deployment environments, or runs, such as database addresses, service ports, debug modes, data paths, and references to secrets.

A DSL file can describe application configuration without hardcoding environment-specific values:

~~~yaml
application:
  name: order-service
  server:
    host: 0.0.0.0
    port: $APP_PORT
  database:
    host: $DB_HOST
    port: $DB_PORT
    name: $DB_NAME
    username: $DB_USERNAME
    password: $DB_PASSWORD
~~~

When the runtime loads configuration, it reads variables from the process environment, substitutes or binds them to the corresponding fields, converts values into the required data types, and validates constraints. The `$NAME` syntax in the example is purely illustrative; an actual DSL must precisely specify reference syntax, defaults, escaping, and errors when a variable does not exist.

Environment variables allow the same configuration artifact to be used on developer machines, test environments, staging, and production with differing values. They also serve as a standard interface between applications and containers, orchestration systems, CI/CD, and cloud platforms. However, an environment variable is only a configuration delivery channel; it does not inherently provide schemas, data types, secret protection, or synchronization across processes. The DSL must clearly define how these values are read, validated, prioritized, and protected.

## 1. What Is an Environment Variable?

An environment variable is a name-value pair provided to a process. On many operating systems, a process's environment is inherited from its parent process when a child process is spawned. Programs can read these values through runtime APIs or system libraries.

For example, when launching an application, the environment might contain:

~~~text
APP_ENV=production
APP_PORT=8080
LOG_LEVEL=INFO
DB_HOST=db.internal
DB_PORT=5432
~~~

The application reads the variables and uses them to complete its configuration.

### 1.1. Name and Value

A variable has two parts:

- **Name:** Identifier name, for example `APP_HOST`.
- **Value:** Text value, for example `api.internal`.

Names are case-sensitive on some operating systems, though not all environments follow the same rule. On Windows, environment variable names are generally case-insensitive; on Unix-like systems, they are typically case-sensitive. Therefore, DSL conventions should avoid creating two variables differing only by case.

### 1.2. Values Are Typically Strings

Most process environment APIs return values as strings. `APP_PORT=8080` does not automatically become an integer; the runtime must parse it into an Integer. Similarly, `FEATURE_ENABLED=false` does not automatically become a Boolean.

### 1.3. Process Scope

The environment generally belongs to a process and the child processes spawned from it. Changing the environment inside one process does not automatically update the environment of other running processes.

### 1.4. Not Automatically Global Configuration

Environment variables do not automatically synchronize across multiple machines, containers, or replicas. The deployment platform must supply values to each process or process group under its own policy.

### 1.5. Environment Snapshots

Applications typically read the environment at startup and build an internal configuration. If external environment values change afterward, a running process does not necessarily pick up the change. To support reloading, the runtime needs an explicit mechanism to re-read configuration sources.

## 2. Role in a Configuration DSL

A configuration DSL describes the desired state or behavior of an application. Some information stays stable per project, while other values vary by deployment environment. Environment variables create a boundary between shared configuration and values supplied at runtime.

### 2.1. Separating Configuration from Source Code

There is no need to hardcode hostnames, ports, or specific paths into application logic. The same DSL file can reference `DB_HOST`, while each environment supplies the matching value.

### 2.2. Sharing Artifacts Across Environments

A project can package the same configuration file and deploy it across multiple places. Differences are injected into the process environment rather than editing files before every release.

### 2.3. Integrating with Operations Platforms

Container runtimes, orchestrators, CI/CD runners, and cloud platforms typically provide mechanisms to pass environment variables into processes. The DSL runtime can leverage this common interface.

### 2.4. Supplying Configuration at Deployment Time

Some values are only known at deploy time, such as hostnames of dependent services or dynamically allocated ports. Environment variables allow supplying them when the application launches.

### 2.5. Keeping Secrets Out of Repositories

The environment can carry secret values supplied by the platform, though keep in mind that environment variables are not a secret manager. Consider provisioning, read permissions, logs, process dumps, and credential lifecycles.

### 2.6. Supporting the Same DSL Across Multiple Platforms

If the DSL defines a clear environment contract, applications can run on personal machines, containers, or servers without altering configuration semantics.

## 3. Distinguishing Environment Variables from Other Configuration Sources

An application typically has multiple configuration sources, each with its own traits and purpose.

| Source | Example | Characteristics |
|---|---|---|
| DSL defaults | port = 8080 | Used when no override applies |
| Configuration file | application.yml | Structured, easily versioned |
| Environment variable | APP_PORT=8080 | Simple flat interface for processes |
| Command-line argument | --port 8080 | Suitable for per-run overrides |
| Secret manager | Secret reference | Manages credentials and access control |
| Remote config service | Config center | Supports centralized updates |
| Runtime API | Application-supplied value | Depends on program logic |

### 3.1. Configuration Files

JSON, YAML, TOML, or DSL files can express nested structures, lists, and data types. Environment variables are flatter, so naming conventions are needed to represent nested fields.

### 3.2. Command-Line Arguments

CLI arguments suit values changed for a single run or administrative task. Precedence rules between CLI and environment are needed to avoid unpredictable outcomes.

### 3.3. Secret Managers

Secret managers store credentials, tokens, and keys with access control, auditing, and rotation. An environment variable can hold a secret value or simply hold the name/path referencing a secret. The second approach decouples secret lifecycles from configuration files.

### 3.4. Remote Configuration

A config service can distribute dynamic configuration to multiple instances. It must handle authentication, caching, versioning, and network failures. Environment variables are simpler but are typically fixed for the process lifetime.

### 3.5. Do Not Turn Everything into Environment Variables

A huge list of flat variables is hard to read and hard to validate. Use structured files for complex configuration, and environment variables for deployment-level overrides or platform-injected inputs.

## 4. Variable Naming Conventions

Variable names should be consistent so operators, deployment tools, and runtimes share the exact same understanding.

### 4.1. Uppercase and Underscores

A common convention uses uppercase letters, digits, and underscores:

~~~text
APP_ENV
APP_PORT
DB_HOST
DB_PORT
DB_USERNAME
LOG_LEVEL
~~~

Names should be meaningful and avoid obscure abbreviations.

### 4.2. Application Prefixes

Prefixes avoid collisions with operating system, runtime, or other application variables:

~~~text
ORDER_APP_ENV
ORDER_DB_HOST
ORDER_DB_PORT
ORDER_FEATURE_SCHEDULER
~~~

For large applications, prefixes can also reflect modules or subsystems.

### 4.3. Mapping from Nested Structures

A convention can use underscores to represent paths:

| DSL Field | Environment Name |
|---|---|
| server.port | APP_SERVER_PORT |
| database.host | APP_DATABASE_HOST |
| database.pool.maxSize | APP_DATABASE_POOL_MAX_SIZE |
| logging.level | APP_LOGGING_LEVEL |

If field names contain underscores or special characters, escaping rules or explicit mappings are required so two distinct paths never map to the same variable name.

### 4.4. Namespaces and Prefixes

A DSL can declare a default prefix:

~~~text
environment {
    prefix = "ORDER_"
}
~~~

Then `database.host` maps to `ORDER_DATABASE_HOST`. Prefixes must be applied consistently and may be overridable at the application level if allowed by specification.

### 4.5. Case Sensitivity

Due to platform differences, standardize on one canonical form, usually uppercase. The runtime may normalize names during lookup, but must detect collisions rather than silently picking one variable.

### 4.6. Avoid Overly Generic Names

Names such as `PORT`, `USER`, `PATH`, or `HOME` may already carry special meaning in the operating system or execution environment. Application prefixes reduce collisions and unexpected behavior.

## 5. Declaring Environment Variables in a DSL

A DSL should describe which variables may be read, which are required, their data types, defaults, and constraints. This turns the environment into a controlled part of configuration.

### 5.1. Declaring a Variable

Illustrative syntax:

~~~text
environment {
    APP_PORT: Integer
}
~~~

This declaration tells the runtime to read `APP_PORT` and parse it as an Integer.

### 5.2. Default Values

~~~text
environment {
    APP_PORT: Integer = 8080
}
~~~

If the variable is not provided, the runtime uses the contract default. Defaults should not mask errors for mandatory values like production database credentials.

### 5.3. Required Variables

~~~text
environment {
    DB_HOST: String required
    DB_PASSWORD: Secret required
}
~~~

If a required variable is missing, the application should fail startup with a diagnostic naming the variable and configuration field, without revealing any secret values.

### 5.4. Optional Variables

~~~text
environment {
    TRACE_EXPORTER: String optional
}
~~~

If absent, the field can remain unconfigured or use a default. Distinguish an omitted optional variable from an explicitly provided empty string.

### 5.5. Value Constraints

~~~text
environment {
    APP_PORT: Integer = 8080
        min = 1
        max = 65535
}
~~~

The runtime parses the value and checks the valid domain. A numeric string outside the range is still an invalid configuration.

### 5.6. Descriptions and Documentation

Each variable should have a description, unit, default, non-sensitive example, and applicable environments. Documentation can be generated from the schema to avoid drift between code and READMEs.

## 6. Variable Substitution in Configuration Values

A DSL can support referencing environment variables directly inside configuration file values.

### 6.1. Direct References

~~~yaml
server:
  port: $APP_PORT
~~~

The runtime reads the variable name and substitutes its value. Actual syntax may use another placeholder style, provided the grammar is unambiguous.

### 6.2. References Inside Strings

~~~yaml
database:
  url: "jdbc:postgresql://$DB_HOST:$DB_PORT/$DB_NAME"
~~~

When interpolation inside strings is supported, the runtime must specify escaping, encoding, and special-character handling. Values containing spaces, quotes, or control characters may need proper quoting or encoding.

### 6.3. Default Values in Placeholders

Some DSLs support reference expressions with defaults:

~~~text
port = env("APP_PORT", default = "8080")
~~~

Or a dedicated placeholder syntax. Distinguish defaults declared in the schema from defaults at each call site; if both exist, precedence rules must be published.

### 6.4. Required Placeholders

If a required variable is missing, the resolver should produce an actionable configuration error. Do not substitute the string `"null"` or an empty string unless that is a declared valid value.

### 6.5. Escaping Reference Symbols

If users need literal text resembling placeholder syntax, the DSL must provide an escape mechanism. For instance, a configuration containing the user-facing text `$APP_PORT` does not necessarily want the runtime to expand it.

### 6.6. Recursive Interpolation

Suppose `SERVICE_URL` contains a string referencing another variable. The runtime must specify whether nested interpolation is allowed, enforce depth limits, and detect reference cycles. Disallowing recursion by default is usually safer and easier to understand.

### 6.7. Interpolation Across Data Types

Interpolation may happen before or after type parsing. For an Integer value, the string is typically retrieved from the environment and then parsed into a number. For complex structures, use the DSL parser rather than arbitrary string concatenation.

## 7. Converting Strings to DSL Types

Environment variables are normally plain text, whereas a DSL may require Integers, Booleans, Durations, URIs, enums, or collections.

### 7.1. Integers and Decimals

~~~text
APP_PORT=8080
PAYMENT_LIMIT=250000.50
~~~

The runtime must parse according to a specified locale and format. For machine configuration, always use a dot as the decimal separator rather than relying on the OS locale.

### 7.2. Booleans

~~~text
FEATURE_SCHEDULER=true
FEATURE_METRICS=false
~~~

Specify accepted literals such as `true` and `false`, optionally allowing case-insensitivity per policy. Avoid ad-hoc interpretations like `yes`, `on`, or `1` unless documented in the DSL.

### 7.3. Durations

~~~text
REQUEST_TIMEOUT=30s
RETRY_DELAY=500ms
~~~

Durations require explicit units. The value `30` cannot be interpreted accurately without knowing whether it means milliseconds, seconds, or minutes.

### 7.4. Enums

~~~text
LOG_LEVEL=INFO
APP_ENV=production
~~~

The runtime verifies that the value belongs to the valid enum set. Case-insensitive matching may be allowed during parsing, provided the internal representation is canonicalized.

### 7.5. URIs and Endpoints

~~~text
DB_URL=postgresql://db.internal:5432/orders
~~~

After parsing, the runtime should validate scheme, host, port, and URI-type constraints rather than merely checking for an expected prefix.

### 7.6. Lists and Maps

A flat environment variable can represent a list using JSON:

~~~text
ALLOWED_ORIGINS=["https://a.example","https://b.example"]
~~~

Or using a delimiter:

~~~text
ALLOWED_ORIGINS=https://a.example,https://b.example
~~~

When using a delimiter, specify how to escape elements containing the delimiter character itself. For nested structures, structured configuration files or config/secret stores are generally more suitable than long flat strings.

### 7.7. Null and Empty Strings

An unset variable, a variable set to an empty string, and a literal `null` are three distinct states. The DSL must specify how they are represented and converted. Never assume an empty string automatically means `null`.

### 7.8. Unicode and Encoding

Values may contain Unicode. The runtime must read using the platform's encoding and avoid corrupting characters when transferring from process environment to model. Variable names should remain restricted to a portable character set, while values may be broader.

## 8. Precedence Rules Across Configuration Sources

When the same field appears in multiple sources, the runtime must specify which source wins.

### 8.1. A Typical Precedence Order

A system may use the order:

1. Schema defaults.
2. Shared configuration file.
3. Profile or environment file.
4. Environment variables.
5. Command-line arguments.
6. Explicit override via administrative API.

This is only one architectural choice. The DSL must publish its actual ordering; there is no single universal order mandated for all applications.

### 8.2. Example

Suppose a file specifies `server.port = 8080`, while the environment specifies `APP_PORT=9090`. If environment variables outrank files, the runtime uses `9090`.

### 8.3. Field-Level Precedence

Not every field needs to allow overrides from every source. Certain security or immutable fields may be set only by administrative sources.

### 8.4. Merge vs. Replace

For scalars, the higher-priority source usually replaces the lower one. For lists and maps, specify merge vs. replace. Automatic list appending can inadvertently retain unwanted values from a default file.

### 8.5. Null and Empty Values During Overrides

An empty value might clear a prior value or be considered invalid. Specify how deletion is represented and how required fields behave.

### 8.6. Explaining Configuration

The runtime or CLI can provide a command explaining each field's origin—for example, showing `server.port` came from `APP_PORT`. When doing so, mask sensitive values and display only safe source metadata.

## 9. Profiles and Environment Separation

Profiles are configuration sets tailored to a runtime purpose, such as `development`, `test`, `staging`, or `production`.

### 9.1. Environment Name

~~~text
APP_ENV=development
~~~

This value can determine which profile is loaded. Profile names should belong to a predefined set and never automatically unlock dangerous capabilities simply from arbitrary string values.

### 9.2. Profile-Based Configuration

~~~text
profile development {
    logging.level = DEBUG
    feature.mockPayments = true
}

profile production {
    logging.level = INFO
    feature.mockPayments = false
}
~~~

The environment can select the profile, while specific values like endpoints and credentials are still passed via appropriate sources.

### 9.3. Avoid Dangerous Implicit Profiles

If `APP_ENV` is missing or misspelled, the runtime should not silently pick `production` or `development` via obscure heuristics. Provide a documented default or require explicit configuration.

### 9.4. Do Not Store Secrets in Profiles

Profiles should define shared behaviors and policies. Real credentials must come from secret stores or secure mechanisms rather than being committed into profile files.

### 9.5. Controlling Features by Environment

Features such as debug endpoints, mock services, or verbose logging may be allowed only in development. Validators can prevent enabling them in a production profile.

## 10. `.env` Files and Local Development Environments

`.env` files are often used to load name/value pairs into the environment during local development.

### 10.1. Example `.env` File

~~~text
APP_ENV=development
APP_PORT=8080
DB_HOST=localhost
DB_PORT=5432
DB_NAME=orders_dev
~~~

A tool such as `dotenv` reads the file and populates the process environment or supplies a configuration map to the application.

### 10.2. `.env` Is Not a Shell Standard

Different `dotenv` libraries vary in quoting, multiline support, comments, and interpolation. Never assume every `.env` file can be executed directly by a shell or interpreted identically across tools.

### 10.3. Template Files

A repository can include `.env.example` with variable names and dummy placeholders:

~~~text
APP_ENV=development
APP_PORT=8080
DB_HOST=localhost
DB_USERNAME=replace-me
DB_PASSWORD=replace-me
~~~

Real files holding machine-specific values are typically added to the ignore list. Never put real credentials into template files.

### 10.4. Never Commit Real `.env` Files

If `.env` contains secrets, exclude it from Git and audit repository history if committed accidentally. Deleting the file in a new commit does not invalidate exposed secrets; leaked credentials must be rotated.

### 10.5. Load Only in Appropriate Environments

Production typically receives its environment from the deployment platform or secret manager. Do not automatically read an arbitrary `.env` file from the production working directory unless that is explicitly part of the operational contract.

### 10.6. Load Order

If the process environment already defines a variable, the `dotenv` loader must specify whether to overwrite it. Usually, values supplied explicitly by the execution environment take precedence over local files, though exact behavior depends on the library.

## 11. Environment Variables and Secrets

Secrets include passwords, API tokens, private keys, signing keys, connection credentials, and other authentication data.

### 11.1. Environment Variables Do Not Encrypt Secrets

Values placed in the environment can still leak via debug logs, process inspection, crash dumps, diagnostic endpoints, or admin tools. Exposure depends on the operating system and deployment platform.

### 11.2. Use a Secret Manager

A secret manager handles permissions, rotation, auditing, and versioning. The runtime can retrieve secrets via SDK, file mounts, or identity-based access and provide them to DSL configuration.

### 11.3. Pass References Instead of Values

A configuration may declare:

~~~text
database.password = secret("production/order-db-password")
~~~

The name and syntax are illustrative. The secret resolver fetches the value from the configured provider while the DSL file holds only the reference.

### 11.4. Secrets via Environment

If a platform supports passing secrets only through environment variables, restrict process inspection rights, avoid dumping the environment, never log full configuration, and rotate values on schedule.

### 11.5. Mask Sensitive Values

Diagnostics may record:

~~~text
Configuration error: DB_PASSWORD is missing.
~~~

Never log the actual content of `DB_PASSWORD`. Even on parse errors, the runtime must not embed secret values in exceptions or telemetry.

### 11.6. Secrets on the Command Line

Passing passwords directly via command-line arguments can expose them in process listings or shell history. Prefer secret managers, secure prompts, or platform credential mechanisms whenever possible.

### 11.7. Rotation

If a secret changes while the application is running, the runtime needs to know whether reloading is supported. A connection pool may need to recreate connections; a signing key may require an overlap period accepting both old and new keys.

### 11.8. Least Privilege

A process should receive only the secrets required for its function. Do not pass every environment secret into every service or job.

## 12. Environment Variables in Containers and Orchestration

Containers and orchestrators routinely inject environment variables into containerized processes.

### 12.1. Docker

Environment variables can be passed at container launch via flags or environment files:

~~~text
docker run --env APP_ENV=production --env APP_PORT=8080 order-service
~~~

This command is illustrative. In practice, values may come from compose files, secret stores, or deployment systems.

### 12.2. Compose

Compose can read environment files to configure services. Distinguish variables used for substitution inside the compose file itself from variables actually passed into the container; those two scopes are not always the same.

### 12.3. Kubernetes

Pods can receive environment variables from literals, ConfigMaps, or Secrets. ConfigMaps suit non-sensitive settings; Secrets are for sensitive data, though they still require proper RBAC, encryption at rest, and cluster security policies.

### 12.4. Secret Mounts and File References

Some platforms mount secrets as files instead of environment variables. A DSL can support file-backed secret sources to avoid placing credential contents into the process environment.

### 12.5. Replicas

Each replica receives its own environment when created. Updating a ConfigMap or Secret does not automatically change the environment of already-running containers; a restart or rollout is usually needed for processes to pick up new values.

### 12.6. Immutable Deployment Configuration

To reproduce deployments, associate a config version or checksum with each release. Environment changes should be managed as auditable deployment changes.

## 13. Environment Variables in CI/CD

Pipelines often use environment variables to supply build, test, and deploy parameters.

### 13.1. Stage-Specific Variables

Build, test, and deploy stages may need different values. Avoid sharing one broad-privilege credential across all stages when they can be separated.

### 13.2. CI-Provided Variables

CI runners often expose branch names, commit IDs, build numbers, and workspace paths. DSLs or build scripts can read them to attach metadata to artifacts.

### 13.3. Masking

CI platforms often mask secrets in logs, but never rely exclusively on masking. Applications must still avoid printing environment dumps or exceptions containing secrets.

### 13.4. Scope

Variables may be scoped to a project, pipeline, job, or step. Specify which variables are forwarded to the DSL process and avoid accidentally inheriting unnecessary secrets.

### 13.5. Untrusted Pull Requests

Pipelines running code from forks or untrusted contributors must not receive production secrets. Generators, tests, and build scripts should run with minimal privileges.

### 13.6. Keep Secrets Out of Artifacts

Never embed environment values into manifests or generated sources. If provenance is needed, record only variable names, configuration sources, or public version references.

## 14. Distinguishing Missing, Empty, and Invalid Variables

This is one of the areas that must be specified clearly in DSL configuration.

### 14.1. Missing

The environment lookup does not find the variable name. The runtime can apply a default, skip an optional field, or report an error if required.

### 14.2. Empty Value

The variable exists with an empty string value. For some fields, an empty string is valid; for others, it acts like a missing or invalid setting. Rules must tie to the schema.

### 14.3. Whitespace-Only

The runtime may trim before parsing, but should not trim all values blindly. Passwords or tokens may contain meaningful whitespace.

### 14.4. Unparseable Values

If `APP_PORT=abc`, the error must state the variable name, expected type, and safely displayable value. Never silently default to `0` or fall back without reporting.

### 14.5. Out-of-Range Values

`APP_PORT=70000` parses as an Integer yet falls outside the valid port range. Type parsing and semantic validation are two distinct steps.

### 14.6. When Does a Default Apply?

The schema must clarify whether a default applies only when the variable is missing, also when empty, or even on parse failure. Normally, parse failures should raise errors rather than silently falling back to defaults, which would mask misconfigurations.

## 15. Configuration Validation and Diagnostics

Environment values loaded at startup must be validated before the application begins serving traffic or executing tasks.

### 15.1. Required Variables

Check all required variables and report errors together when possible. This lets operators fix multiple mistakes in one pass instead of restarting repeatedly.

### 15.2. Type Validation

Parse strings into DSL types such as Integer, Boolean, Duration, URI, enum, or list.

### 15.3. Range and Format Validation

Check numeric bounds, URL formatting if applicable, name patterns, schemes, and domain constraints.

### 15.4. Cross-Field Validation

Some fields are valid only in combination. For example, enabling TLS may require a certificate reference; choosing a PostgreSQL database type requires a matching URL scheme.

### 15.5. Source-Attributed Diagnostics

A diagnostic should indicate the variable name, corresponding DSL field, configuration source, expected type or constraint, and remediation steps.

### 15.6. Do Not Expose Secrets

Messages should report only the variable name and status. If displaying an invalid value is helpful, classify sensitivity first and redact before logging.

### 15.7. Fail Fast

If mandatory configuration is invalid, abort startup early. Running with incomplete configuration causes delayed failures that are harder to diagnose.

### 15.8. Validation Mode

A CLI can provide a `validate config` command that reads and reports errors without opening listeners or connecting to external services unless needed. This is valuable in pipelines.

## 16. Loading Configuration and Process Lifecycle

When environment values are read impacts updatability and consistency.

### 16.1. Load at Startup

The simplest model reads the environment once at startup, constructs an immutable configuration object, and passes it to components. This is easy to test and prevents modules from seeing different values within the same process.

### 16.2. Lazy Lookup

Some applications read variables on demand. While useful for changing values, this makes behavior sensitive to read timing and obscures the application's overall active configuration.

### 16.3. Reloading

If reloading is supported, the runtime must specify which sources can change, who triggers reload, and how updates apply atomically. A process's environment is rarely a natural push-update source; restarts, signals, or a dedicated config provider may be required.

### 16.4. Atomic Configuration Snapshots

When reloading multiple fields, build a new snapshot, validate it completely, and switch to it at a consistent boundary. Avoid states where a module sees a new host alongside an old port during an update.

### 16.5. Restart Required

Some settings cannot be reloaded safely, such as JVM options, listener ports, or native library settings. The runtime must mark them as restart-required.

### 16.6. Rotation and Connection Pools

Rotating credentials may require closing old connections and creating a new pool. Never merely update a password string in a config object while leaving previously authenticated connections open indefinitely.

## 17. Mapping Environment Variables to Nested Configuration

Environment variables form a flat namespace. A DSL needs rules to translate flat names into nested configuration paths.

### 17.1. Prefixes and Separators

Example convention:

~~~text
APP_DATABASE_HOST=db.internal
APP_DATABASE_POOL_MAX_SIZE=20
APP_SERVER_PORT=8080
~~~

The `APP_` prefix defines scope; remaining segments represent the path. Underscores can act as separators, provided ambiguity with field names already containing underscores is avoided.

### 17.2. Explicit Mapping

A schema can declare mappings explicitly:

~~~text
config database.host from env("DB_HOST")
config database.port from env("DB_PORT")
config server.port from env("APP_PORT")
~~~

Explicit mappings are clear and avoid automatic name guessing, at the cost of maintaining the declaration list.

### 17.3. Automatic Mapping

With a stable naming convention, the runtime can automatically map `APP_DATABASE_HOST` to `database.host`. Rules must handle acronyms, camelCase, underscores, and collisions.

### 17.4. Nested Maps

If configuration contains dynamic maps, a prefix like `APP_LABELS_` can collect child entries. Define how keys containing underscores or special characters are handled.

### 17.5. List Indices

Some frameworks use numeric suffixes for list items, such as `APP_SERVERS_0_HOST`. The DSL must specify 0-based vs. 1-based indexing, handling of gaps, and element ordering.

### 17.6. Collisions

If two distinct fields normalize to the same environment variable name, the schema must raise an error at compile time or startup. Never pick one field based on unstable iteration order.

## 18. Environment Variables and DSL Schemas

Schemas define the configuration contract across DSL files, runtimes, and deployment environments.

### 18.1. Schema Entries

An entry may include the environment variable name, config field path, data type, required/optional flag, default, constraints, sensitivity level, description, example, and applicable profiles.

### 18.2. Schema Example

~~~yaml
environment:
  - name: APP_PORT
    path: server.port
    type: integer
    required: false
    default: 8080
    minimum: 1
    maximum: 65535
    description: HTTP listening port

  - name: DB_PASSWORD
    path: database.password
    type: secret
    required: true
    sensitive: true
~~~

### 18.3. Documentation Generation

From the schema, the toolchain can generate environment variable tables in READMEs or deployment guides. This reduces drift between implementation and operational documentation.

### 18.4. Generating Sample Configurations

Generate `.env.example` or sample manifests containing only variable names and safe placeholders. Never pull live values from the running environment when generating examples.

### 18.5. Schema Compatibility

When renaming variables or changing types, provide a migration guide or transition alias. Removing a variable actively used by deployments can break startup in older environments.

### 18.6. Deprecation

Schemas can mark legacy variables deprecated, specify the replacement name, and note the planned removal version. The runtime can accept old variables during a transition window while emitting warnings without printing values.

## 19. Portability Across Operating Systems and Shells

Variable names and values can be affected by operating system, shell, and launcher rules.

### 19.1. Case Sensitivity

Unix-like systems usually distinguish `APP_PORT` from `app_port`, whereas Windows generally does not. Using canonical uppercase and detecting post-normalization collisions improves portability.

### 19.2. Valid Characters in Names

Portable environment variable names use ASCII letters, digits, and underscores; avoid relying on dots, hyphens, or Unicode in variable names if cross-platform execution is needed.

### 19.3. Shell Expansion

Shells may expand `$NAME` before launching a command. When passing values containing special characters, quote them properly according to shell rules. The DSL parser and shell parser are separate layers; do not confuse placeholder syntax inside files with shell syntax.

### 19.4. Whitespace and Newlines

Environment values can contain spaces, and some platforms allow newlines, though many tools handle multiline values inconsistently. For certificates or private keys, mounted files or secret stores are generally easier to manage.

### 19.5. Encoding

Do not assume every launcher and OS uses the exact same encoding in all situations. Text configuration values should be normalized and tested with Unicode if required by the domain.

### 19.6. Size Limits

Operating systems and platforms enforce limits on environment size or total command/process metadata. Never use a single giant variable to pass an entire configuration or certificate chain.

### 19.7. Path Separators

Paths use different separators across operating systems. DSLs should use path abstractions and normalize at filesystem boundaries instead of concatenating strings with arbitrary slashes.

## 20. Configuration Patterns by Environment

A project can share one DSL structure while supplying different values for each environment.

### 20.1. Development

~~~text
APP_ENV=development
APP_PORT=8080
LOG_LEVEL=DEBUG
DB_HOST=localhost
DB_PORT=5432
DB_NAME=orders_dev
~~~

Development can use local services, test data, and verbose logging. Secrets should still come from safe local sources or dummy credentials.

### 20.2. Test

~~~text
APP_ENV=test
APP_PORT=0
LOG_LEVEL=WARN
DB_HOST=127.0.0.1
DB_PORT=55432
DB_NAME=orders_test
~~~

Test can use dynamic ports or ephemeral databases. The runtime must specify whether port `0` means requesting an OS-assigned port.

### 20.3. Staging

~~~text
APP_ENV=staging
APP_PORT=8080
LOG_LEVEL=INFO
DB_HOST=staging-db.internal
DB_PORT=5432
DB_NAME=orders_stage
~~~

Staging should mirror production topology and policies while using isolated data, credentials, and endpoints.

### 20.4. Production

~~~text
APP_ENV=production
APP_PORT=8080
LOG_LEVEL=INFO
DB_HOST=prod-db.internal
DB_PORT=5432
DB_NAME=orders
~~~

Production credentials are supplied via a secret provider or secure platform mechanism, never placed in configuration examples or repositories.

### 20.5. Never Infer All Values from Environment Name Alone

`APP_ENV=production` does not automatically tell the app its database host, region, or feature policies. Those values must be supplied explicitly via config sources or secret providers.

## 21. Managing Configuration Across Multiple Instances

A service running multiple replicas must ensure every instance receives consistent, traceable configuration.

### 21.1. Configuration Uniformity

Replicas of the same release generally need identical functional configuration. If instances receive different environments, behavior becomes inconsistent and hard to debug.

### 21.2. Instance-Specific Values

Values such as hostname, pod name, or instance ID may differ across replicas. Distinguish instance metadata from shared business configuration.

### 21.3. Rolling Updates

When environment settings change, orchestrators create new replicas and replace old ones. This enables gradual transitions, provided the two configurations remain compatible during the rollout.

### 21.4. Configuration Versions

Attach a config revision or checksum to deployment metadata. When two replicas behave differently, operators can compare their revisions.

### 21.5. Never Use Environment Variables as a State Store

The environment is a configuration input, not a place to store business state. Never write job progress, sequence numbers, or continuously changing data into environment variables.

## 22. Reloading and Dynamic Configuration Updates

Traditional environment variables fit process-startup configuration. Dynamic updates need additional mechanisms.

### 22.1. Restart-Based Reloads

The platform updates environment values by spawning new processes or containers. This is predictable because configuration is re-read cleanly on startup.

### 22.2. Signal-Based Reloads

Some applications listen for signals to re-read configuration files. A process's own environment usually remains unchanged; the signal triggers reloading from sources the application can re-read.

### 22.3. Config Providers

If continuous updates are required, use a config provider or remote config service with versioning and notifications. The DSL can merge provider values under an explicit policy.

### 22.4. Atomic Switching

Load and validate the new snapshot before switching to it. If the new configuration is invalid, retain the old snapshot and report errors rather than leaving the app in a half-updated state.

### 22.5. Rollbacks

Preserve earlier revisions or support rolling back to prior deployments. Configuration can affect schemas and side effects; rollbacks must consider data compatibility rather than merely restoring environment strings.

### 22.6. Auditing Changes

Record who changed configuration, which revision applied, when it occurred, and which instances were affected. Never write secret values into audit logs.

## 23. Security When Using Environment Variables

Environment variables may hold sensitive data and traverse multiple system layers.

### 23.1. Least Privilege

Grant only the variables and secrets a process needs. Isolate service accounts and secret scopes per application or role.

### 23.2. Never Log the Full Environment

Dumping all environment variables in startup logs or exceptions can leak tokens, passwords, and internal infrastructure details. When debugging, use an allowlist of non-sensitive variable names and mask values.

### 23.3. Sensitivity Metadata

DSL schemas can mark sensitive fields. Loggers, config inspectors, and reports must honor that metadata.

### 23.4. Process Inspection

On some systems, users with sufficient privileges can inspect another process's environment. Apply proper OS permissions, container isolation, and secure secret delivery mechanisms.

### 23.5. Crash Dumps and Diagnostic Bundles

Crash dumps or support bundles can capture the environment. Collection tools must filter or protect that data.

### 23.6. Never Put Secrets in Variable Names

Variable names should describe purpose, such as `DB_PASSWORD`, rather than embedding secret values or sensitive details. Avoid generating dynamic variable names from sensitive data.

### 23.7. Rotation and Expiration

Credentials should have expiration times and rotation procedures. Runtimes must handle receiving new credentials, recreating connections, or restarting as required.

### 23.8. Secret Scanning

Repositories can use secret scanning to catch committed credentials. `.env` files, logs, generated configs, and test fixtures should all fall within scanning scope.

## 24. Observing and Explaining Configuration

When an application misbehaves due to environment settings, operators need to know which variables were read and where values originated without exposing secrets.

### 24.1. Configuration Reports

A safe report might display:

| Field | Source | Status |
|---|---|---|
| server.port | APP_PORT | Loaded |
| database.host | DB_HOST | Loaded |
| database.password | Secret provider | Loaded, value masked |
| logging.level | Default | Using default value |

### 24.2. Missing Variable Diagnostics

Missing-variable errors should name the variable, target field, and how to supply it. Never emit only a generic "configuration failed" message.

### 24.3. Effective Configuration

Runtimes can display merged effective configuration across sources. Sensitive fields must be redacted, and access to the report must be controlled.

### 24.4. Provenance

Record the origin of each value—default, file, environment, CLI, or secret provider. Provenance explains why a field holds its current value.

### 24.5. Metrics

Track reload successes/failures, missing configs, validation failures, and active revisions. Never place variable values into metric labels.

## 25. Testing Configurations That Use Environment Variables

Tests should verify reading, parsing, precedence, errors, and test isolation.

### 25.1. Injecting the Environment

Provide an abstraction or API accepting a map of environment variables for testing. This avoids depending on the test runner host's real environment.

### 25.2. Testing Defaults

Omit variables from the test environment and verify defaults apply properly. Separately test missing variables vs. empty-string variables.

### 25.3. Testing Required Variables

Omit required variables and verify the runtime returns diagnostics containing the variable name, target field, and proper exit behavior.

### 25.4. Testing Types

Verify valid integers, out-of-range integers, invalid booleans, unitless durations, non-existent enums, and mismatched URI schemes.

### 25.5. Testing Precedence

Set the same field across a file, environment variable, and CLI flag. Verify the highest-priority source wins per spec. Verify merge/replace semantics for lists and maps.

### 25.6. Testing Profiles

Test `development`, `test`, `staging`, `production`, and unknown profiles. Verify features forbidden in production cannot be enabled accidentally.

### 25.7. Testing Secret Redaction

Supply dummy sensitive values in tests and verify they never appear in logs, exceptions, reports, or telemetry.

### 25.8. Testing Portability

Test naming normalization, case collisions, path separators, and parsing across supported platforms.

### 25.9. Testing Reloads

If reloading is supported, verify the old snapshot remains active when a new snapshot is invalid, and that successful switches are atomic.

### 25.10. Keep Tests Independent

A process's environment is shared across tests running in the same process. Restore values after tests or use isolated config providers so tests run safely independently and in parallel.

## 26. Comprehensive Example: Configuring an Order Service

Suppose a DSL application has the configuration file:

~~~yaml
application:
  name: order-service
  profile: $APP_ENV

server:
  host: 0.0.0.0
  port: $APP_PORT

database:
  url: $DB_URL
  username: $DB_USERNAME
  password: $DB_PASSWORD
  pool:
    maxSize: $DB_POOL_MAX

logging:
  level: $LOG_LEVEL
~~~

The DSL schema specifies:

| Variable | Type | Required | Default or Constraint |
|---|---|---|---|
| APP_ENV | Enum | Yes | development, test, staging, production |
| APP_PORT | Integer | No | 8080; 1–65535 |
| DB_URL | URI | Yes | Supported PostgreSQL scheme |
| DB_USERNAME | String | Yes | Non-empty |
| DB_PASSWORD | Secret | Yes | Not displayed in logs |
| DB_POOL_MAX | Integer | No | 20; greater than 0 |
| LOG_LEVEL | Enum | No | INFO |

### 26.1. Local Environment

A local `.env` file may contain:

~~~text
APP_ENV=development
APP_PORT=8080
DB_URL=postgresql://localhost:5432/orders_dev
DB_USERNAME=orders_dev
DB_PASSWORD=local-test-secret
DB_POOL_MAX=5
LOG_LEVEL=DEBUG
~~~

Keep this file out of the repository if it holds credentials. `.env.example` should contain only placeholders.

### 26.2. Production Environment

The deployment platform supplies `APP_ENV`, `APP_PORT`, `DB_URL`, `DB_USERNAME`, `DB_POOL_MAX`, and `LOG_LEVEL`. `DB_PASSWORD` comes from a secret provider or controlled secret injection.

### 26.3. Loading and Validation

The runtime reads sources in the defined order, parses types, and checks profile, port, and pool size. If `DB_URL` or `DB_PASSWORD` is missing, the application stops before opening listeners.

### 26.4. Safe Error Reporting

Messages may state `DB_POOL_MAX must be a positive integer` or `DB_PASSWORD is required`. Never log `DB_PASSWORD`'s contents or the full connection URL if the URL could embed credentials.

### 26.5. Changing Values

Changing `APP_PORT` usually requires spawning a new process or container to bind the new port. Changing `DB_PASSWORD` requires executing the proper credential and connection pool refresh procedure.

## 27. Common Mistakes

### 27.1. Treating Every Environment Value as a Valid String

The environment returns text, whereas the DSL may require specific types. Parse and validate instead of passing raw strings throughout every component.

### 27.2. Failing to Distinguish Missing from Empty

An unset variable and an empty-string variable can mean different things. Schemas must specify behavior per field.

### 27.3. Using Defaults to Mask Errors

If a required variable is missing, falling back to a dummy default can cause the app to connect to the wrong service or run with wrong permissions. Required fields should fail fast.

### 27.4. Leaving Precedence Unspecified

Files, environment, and CLI may all set the same field. Without a priority order, behavior depends on implementation details or load order.

### 27.5. Stuffing Complex Configuration into One Variable

A single variable holding massive JSON or delimited strings is hard to read, hard to validate, and prone to escaping bugs. Use structured configuration files for complex data.

### 27.6. Committing Real `.env` Files

Credentials can leak in the repository and Git history. Use non-sensitive template files, ignore real files, and rotate secrets if exposed.

### 27.7. Printing the Entire Environment for Debugging

Startup logs or crash reports can expose tokens, passwords, and internal endpoints. Use allowlists and redaction.

### 27.8. Assuming the Environment Updates Automatically

Processes typically read the environment at launch time. Updating variables in an orchestrator does not automatically mutate the snapshot of already-running processes.

### 27.9. Using Overly Generic Variable Names

Names like `PORT` or `USER` can collide with external environments. Use application-specific prefixes.

### 27.10. Ignoring OS Differences

Case sensitivity, allowed name characters, quoting, and paths differ between Windows and Unix-like systems. Test portable conventions across platforms.

### 27.11. Passing Secrets on the Command Line

Command lines can appear in shell history or process listings. Prefer secret stores or secure credential mechanisms.

### 27.12. Skipping Pre-Traffic Validation

Configuration errors can surface late when the first user invokes a feature. Validate all required fields before marking the application ready.

## 28. Design Principles for Environment Configuration in a DSL

A good configuration DSL turns environment variables into an interface with clear schemas and semantics.

### 28.1. Declare the Contract

Define name, type, required/optional, default, constraints, and description for every variable. Avoid variables existing only in code without documentation.

### 28.2. Stable Naming Conventions

Use application prefixes, canonical uppercase, and clear path-mapping rules. Detect collisions before runtime starts.

### 28.3. Strict Parsing

Convert text to DSL types explicitly. Distinguish missing, empty, malformed, and out-of-range states.

### 28.4. Published Precedence

Specify ordering across defaults, files, profiles, environment, CLI, and remote providers. Specify merge vs. replace for collections.

### 28.5. Dedicated Source for Secrets

Use a secret manager or secret references whenever possible. If environment variables must be used, control permissions and never log values.

### 28.6. Validate Before Running

Verify required variables, types, bounds, and cross-field constraints before opening listeners or running jobs.

### 28.7. Consistent Snapshots

Load and validate into a consistent config object. When reloading, build a new snapshot and switch atomically.

### 28.8. Portability

Choose naming and encoding rules suited to multiple operating systems. Avoid depending on shell expansion or specific path separators.

### 28.9. Safe Observability

Expose configuration sources and status while masking sensitive values. Never put secrets into metrics, reports, or crash bundles.

### 28.10. Document and Test Against the Schema

Generate `.env.example`, READMEs, and config references from the schema. Test defaults, precedence, profiles, redaction, and reloading against the same contract.

## 29. Key Terms to Remember

| Term | Meaning |
|---|---|
| Environment Variable | Name-value pair supplied to a process |
| Process Environment | Set of environment variables readable by a process |
| Environment Lookup | Operation to look up a value by variable name |
| Interpolation | Substituting a placeholder in configuration with a referenced value |
| Environment Prefix | Prefix used to group variables of an application or module |
| Configuration Schema | Contract describing names, types, defaults, and constraints |
| Type Coercion | Converting text values into DSL data types |
| Required Variable | Variable that must be supplied |
| Default Value | Value used when configuration sources omit a value |
| Configuration Precedence | Priority order among multiple configuration sources |
| Profile | Set of configurations tailored to an environment or run mode |
| Dotenv | Tool or convention for loading variables from a `.env` file |
| Secret Manager | Service managing credentials and sensitive data |
| Secret Reference | Name or path referencing a secret |
| Redaction | Masking sensitive values before writing logs or reports |
| Config Snapshot | Consistent configuration captured at a point in time |
| Config Reload | Process of reading and applying new configuration |
| ConfigMap | Mechanism for supplying non-sensitive config in Kubernetes |
| Rolling Update | Replacing instances in waves to maintain service availability |
| Provenance | Origin metadata of a configuration value |
| Least Privilege | Granting only the minimum permissions and secrets required |
| Environment Collision | Two configuration fields mapping to the same variable name |

Environment variables offer a simple, universal interface for passing configuration from an execution platform into a DSL process. To use them safely, a DSL must define variable names, data types, defaults, requiredness, interpolation, precedence, and error reporting. Sensitive values must be managed via secret providers or appropriate safeguards, and configurations must be parsed and validated before the application serves traffic. When schemas, naming conventions, profiles, container integration, reload policies, and testing are designed cohesively, the same DSL project can run across multiple environments while preserving predictability, traceability, and operational safety.
