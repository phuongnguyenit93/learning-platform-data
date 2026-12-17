# Data Types, Value Validation, and Configuration Errors

## 1. Why does configuration need data types and validation?

Configuration determines how a program starts and operates in a specific environment: network ports, data paths, timeouts, memory limits, worker counts, security modes, endpoints, and many other parameters. Configuration sources often store values as text or generic data structures, whereas the program requires typed values with unambiguous meanings.

If a program simply reads a string and uses it directly, errors may surface late and become hard to diagnose:

- A port value contains letters instead of an integer.
- A timeout is negative or exceeds an API limit.
- A boolean is written as a string that the parser interprets differently from expectations.
- A relative path is resolved against the wrong working directory.
- Two mutually exclusive options are enabled simultaneously.
- A required field is missing, yet the program silently falls back to a default value.
- New configuration is partially loaded, causing components to observe an inconsistent state.

This lesson belongs to the **Environment Configuration** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtime independently of programming languages. Runtime in this module refers to the runtime of **programs and software in general**, not specific to any single programming language.

**Main idea:** configuration must be parsed, converted to proper data types, range-checked, and validated for business relationships before use. Configuration errors should be caught early, pinpoint the field and root cause, and never expose secrets.

## 2. Three steps: parse, type check, and validate

Three distinct activities are often grouped together as validation, though they serve different purposes:

1. **Parsing:** reading the input representation and converting it into a structured value. For example, the string 3000 is parsed into an integer.
2. **Type checking/conversion:** verifying that the value matches the type required by the configuration. For example, a port field needs an integer, not a boolean or a list.
3. **Validation:** checking whether the value obeys the program's rules. For example, the port must fall within the allowed range, timeouts must be positive, and endpoints must use a supported scheme.

Example:

~~~text
input text: "4500"
        |
        v
parse integer
        |
        v
typed value: 4500
        |
        v
validate range: 1..65535
        |
        v
accepted configuration
~~~

Successful parsing does not mean the configuration is valid. The number 90000 can parse cleanly into an integer, yet remain invalid when used as a TCP port.

## 3. Configuration with schemas and contracts

A **configuration schema** describes the shape and rules of a configuration. A schema typically defines:

- Field names and their locations.
- Data types.
- Whether fields are required or optional.
- Default values, if any.
- Value ranges or allowed value sets.
- Relationships between fields.
- Schema version and compatibility rules.
- Data sensitivity levels.

Schemas can be expressed via documentation, data structures, code, or declarative formats. Regardless of representation, the contract must be clear enough that configuration providers and the program share the exact same understanding.

### Conceptual schema example

~~~text
server.port:
    type: integer
    required: true
    minimum: 1
    maximum: 65535

server.read_timeout:
    type: duration
    required: false
    default: 5 seconds
    minimum: 0

server.tls.enabled:
    type: boolean
    required: true
~~~

The bounds shown here are illustrative only. Real values must follow protocol and product requirements.

## 4. String type

Strings are commonly used for:

- Names, labels, and modes.
- Paths or URIs prior to parsing.
- Hostnames, usernames, or identifiers.
- Pattern expressions and formats.
- Configuration text content.

Not every field accepting a string accepts *all* strings. Check:

- Is empty allowed?
- Is whitespace-only allowed?
- Are there length limits?
- Are there Unicode/encoding rules?
- Is it case-sensitive?
- Is whitespace or Unicode normalization needed?
- Does the string contain control characters or prohibited characters?

Do not automatically trim or lowercase every string. Normalization must match the contract; for instance, passwords or tokens may be strictly character-sensitive.

## 5. Boolean type

Booleans represent two states: true/false. When the source is text, the parser must explicitly define accepted notations.

For example, a strict contract might accept:

~~~text
true
false
~~~

Another contract might also accept TRUE/FALSE or yes/no. What matters is avoiding different components interpreting values differently.

### Common pitfalls

- Treating any string other than false as true.
- Testing the string "false" with a non-empty string check, resulting in true.
- Arbitrarily accepting values such as on, enabled, or 1 without documenting them.
- Treating a missing value as false even though the field is required.

If misconfigured, clearly report that the boolean field received an invalid value and list the accepted representations.

## 6. Integer type

Integers are commonly used for:

- Ports or status codes.
- Worker counts and retry counts.
- Element sizes or queue limits.
- Connection counts.
- Request limits.

Integer validation should check:

- Can the input be parsed as an integer?
- Does it contain a decimal fraction?
- Is it signed/negative?
- Does it exceed the type's representation limits?
- Does it exceed the business domain bounds?
- Is there an overflow risk during subsequent calculations?

Do not parse a floating-point number and truncate its fractional part into an integer unless permitted by the contract. For example, 3.9 does not automatically mean 3 workers.

## 7. Floating-point and decimal types

Real numbers are commonly used for ratios, coefficients, thresholds, or measurements. However, choose an appropriate representation:

- Binary floating-point fits many scientific/engineering computations but has representation rounding errors.
- Decimal/fixed-point fits monetary values or calculations requiring exact base-10 rules better.
- Integers with explicit units can fit certain thresholds and counters.

Validation should check:

- Can the value be parsed?
- Is it NaN or infinity?
- Is it within range?
- Is a finite value required?
- Are precision/scale appropriate?
- Does locale cause commas and periods to be parsed differently?

For machine configurations, use locale-independent numeric formats so the same file has a consistent meaning across hosts.

## 8. Enum type and finite value sets

Enums represent one of a predefined set of choices:

~~~text
log.level:
    TRACE
    DEBUG
    INFO
    WARN
    ERROR
~~~

Enums prevent free-form strings such as inf, warningg, or debg. Parsers can enforce case sensitivity or normalize casing before validation.

When adding a new enum value:

- Older runtimes/consumers may not understand that value.
- New configurations may be incompatible with older versions.
- Behavior when encountering an unknown value must be specified.

Do not silently fall back an invalid enum to a default value if doing so alters security levels or critical behavior.

## 9. Duration type and time units

Durations represent time intervals such as timeouts, retry delays, or cache lifetimes. Inputs can be:

- An integer in a specified unit.
- A string with a suffix like ms, s, m, or h.
- A structure containing value and unit.

Avoid bare numbers without explicit units. The value 500 could mean 500 ms, 500 seconds, or 500 minutes depending on the contract.

### Duration checks

- Is the unit supported?
- Is the value negative or zero?
- Does it exceed API/timer limits?
- Does unit conversion overflow?
- Is it rounded when converted to ticks or milliseconds?
- Is this a relative duration or a calendar instant?

Timeouts are usually durations. A scheduled run at 09:00 is civil calendar time requiring timezone/calendar semantics, not a duration.

## 10. Data size type and byte units

Memory, file, or buffer sizes require explicit units:

- B (byte).
- KiB = 1024 bytes.
- MiB = 1024 KiB.
- GiB = 1024 MiB.
- kB, MB, GB in decimal if used by the contract.

Do not use MB and MiB interchangeably without specifying the convention.

Validation should check:

- Is the unit supported?
- Does unit multiplication overflow?
- Does the value fit OS/runtime limits?
- Does the total exceed the overall budget when summing multiple regions?
- Is alignment or a specific multiple required?

For instance, buffer size needs at least one byte and must not exceed the supported maximum; the overall memory budget must also account for stacks, native memory, and overhead.

## 11. Path type

Configuration paths typically point to files or directories that the program needs to read/write. A path must be interpreted in context:

- Absolute path or relative path?
- Is a relative path resolved from the working directory, config file, or application directory?
- Are path separators normalized?
- Are symlinks or path traversals present?
- Does the resource exist?
- Does the process have read/write permissions?
- Does the path point to the right resource type (file vs. directory)?

Do not check only that a path string is non-empty and assume it is usable. Existence or permissions can change between validation time and use time; the application must still handle actual I/O errors.

## 12. URI, endpoint, and network address types

An endpoint may include scheme, host, port, path, and query. Check:

- Is the scheme supported?
- Can the host be parsed?
- Is the port within the valid range?
- Are path/query properly formatted?
- Is TLS mandatory for this scheme or environment?
- Can the host be resolved?
- Does the connection actually succeed?

Successfully parsing a URI does not guarantee the host exists or the service is available. Configuration validation should distinguish syntax errors from runtime connection failures.

## 13. Lists, maps, and nested structures

Configuration can contain lists or maps:

~~~text
workers:
    - name: ingest
      concurrency: 4
    - name: export
      concurrency: 2

features:
    compression: true
    metrics: false
~~~

Structural checks need to determine:

- Can a list be empty?
- Are duplicate items allowed?
- Does a map accept unknown keys?
- Are element names unique?
- Are nesting depth and structural size bounded?
- Which child fields are required?
- Is there a limit on total element count?

Do not accept unbounded nested structures from untrusted sources; parsers must limit size, depth, and element count to avoid excessive resource consumption.

## 14. Nullable types and the difference between missing, null, and empty

Three commonly confused states:

- **Missing:** the field does not appear in the configuration.
- **Null:** the field is present and assigned a null value in the format.
- **Empty:** the field has an empty value, such as an empty string or empty list.

They can carry different meanings:

| State | Possible Meaning |
| --- | --- |
| Missing | Use default, inherit from lower source, or report missing field |
| Null | Explicitly clear value/inheritance or indicate no value |
| Empty string | String provided with zero characters |
| Empty list/map | Structure present with zero elements |

The contract must define each case. Do not automatically treat missing, null, and empty as equivalent.

## 15. Default values (defaults)

Defaults keep configuration concise and provide baseline behavior. However, defaults can also hide errors if misused.

A good default should:

- Be clearly documented in docs/schemas.
- Be safe and suitable for most cases.
- Not grant overly broad permissions.
- Not mask missing required configurations.
- Be observable for diagnostics.

### Not every field should have a default

For example, a required dependency endpoint may need to be declared explicitly. Automatically defaulting to localhost or an assumed endpoint can cause the application to connect to the wrong service without raising an initial config error.

Defaults for security modes, credentials, encryption, or data paths require extra caution.

## 16. Configuration can come from multiple sources

An application can obtain configuration from:

- Program defaults.
- Configuration files.
- Environment variables.
- Command-line arguments.
- A secret manager.
- A remote configuration service.
- Parameters provided by an orchestration platform.
- Values passed directly when instantiating components.

When multiple sources exist, a clear precedence order must be defined. For example, a contract might use:

~~~text
built-in defaults
    < configuration file
    < environment variables
    < command-line arguments
    < explicit runtime override
~~~

This is just one example. There is no universal precedence order for every application.

## 17. Merge and precedence across sources

Combining configurations requires specifying:

- Which source has higher precedence?
- Are maps merged recursively or replaced wholesale?
- Are lists appended or replaced?
- Does a null value clear a lower-source value?
- Can one source delete a key declared in another source?
- Is the provenance of the final value recorded?

For example, a config file declares 4 workers and an environment variable declares 8. If environment takes higher precedence, the effective value is 8. The system should have a way to explain where the final value came from without exposing secrets.

Do not perform implicit merges using undocumented rules; different list/map behaviors can alter configurations drastically.

## 18. Implicit coercion

Coercion is converting a value from one type to another. Implicit coercion can be convenient yet easily hide bugs:

- String "12" to integer 12.
- String "false" treated as true because it is non-empty.
- Float 2.8 truncated to integer 2.
- Empty string converted to 0.
- Null value converted to false or the string "null".

### Policy should be explicit

- Accept only published conversions.
- Reject ambiguous or lossy data.
- Do not truncate/round numbers if the schema requires an integer.
- Do not turn null into a default unless stated in the contract.
- Report the expected input type and the received value.

Strict parsing catches configuration errors at load time rather than causing surprising behavior later.

## 19. Range validation

A value of the right type can still be invalid:

- Worker count must be greater than 0 and not exceed operational limits.
- Retry count must be non-negative.
- Port must fall within protocol-allowed bounds.
- Timeout must not exceed the API-supported maximum.
- Buffer size must be large enough yet stay within the memory budget.
- Ratios must lie within a meaningful domain, such as 0 to 1.

Range checks can include:

- Inclusive minimum/maximum.
- Exclusive minimum/maximum.
- Finite values.
- Multiples or alignment sets.
- Relationships with environment quotas.

Error messages should state the expected range—e.g., worker count must be between 1 and 32—rather than simply reporting invalid value.

## 20. Cross-field validation

A configuration can have individual fields that are all valid on their own, yet invalid in combination.

Examples:

- TLS enabled, yet certificate/key missing.
- Retry count greater than 0, yet retry delay undeclared per contract.
- Minimum workers greater than maximum workers.
- Cache enabled, yet cache size is 0.
- Read timeout larger than the total request deadline.
- Selecting mutually exclusive modes simultaneously.
- Storage mode requires a path, yet the path is missing.

This is **cross-field validation** or semantic validation. It requires understanding the meaning of multiple fields together.

### Example

~~~text
if tls.enabled:
    require tls.certificate
    require tls.private_key

require workers.minimum <= workers.maximum
require request.timeout >= dependency.timeout
~~~

Actual constraints must follow product semantics. Do not add constraints merely because they seem plausible if the contract does not require them.

## 21. Checking consistency with the environment

A configuration can be valid against the schema yet incompatible with the running environment:

- Path syntax is valid, yet permissions are missing.
- Port is valid, yet already bound by another process.
- Device name is valid, yet the device is absent.
- Heap budget is valid on its own, yet exceeds the container memory limit.
- Worker count is valid, yet exceeds the CPU quota.
- Certificate exists, yet has expired.
- DNS name is valid, yet cannot be resolved.

Distinguish between:

1. **Static validation:** checking schema, types, ranges, and field relationships without performing side effects.
2. **Environment validation:** checking environment resources, permissions, and capabilities.
3. **Operational check:** verifying a dependency actually works, typically involving network/I/O and subject to transient failures.

Not every operational failure is a configuration syntax error.

## 22. Parse errors vs. validation errors

These error groups should be reported separately:

| Error Type | Example | Explanation |
| --- | --- | --- |
| Parse error | Malformed YAML/JSON, duration missing unit | Cannot read the input representation |
| Type error | port is a list instead of an integer | Value has the wrong type |
| Range error | worker count is 0 | Value has the right type but is out of range |
| Semantic error | TLS enabled but certificate missing | Multiple fields combined are invalid |
| Environment error | File lacks read permission | Configuration shape is valid, but environment does not satisfy it |
| Dependency error | Cannot connect to database | Dependency unavailable or network failure |

Categorization helps operators know whether to fix a file, change a value, grant permissions, or investigate an external service.

## 23. Report multiple errors at once or stop at the first error?

There are two strategies:

- **Fail-fast:** stop immediately upon encountering the first error.
- **Aggregate validation:** collect multiple independent errors and report them together.

Aggregate validation is convenient when operators need to fix multiple fields in one pass. However, not every error allows safe continuation; if structural parsing fails, subsequent errors may just be spurious cascading consequences.

### Hybrid strategy

- Stop when input structure cannot be understood.
- Once parsed, validate multiple independent fields.
- Run cross-field validation only when involved fields already have valid types.
- Cap the number of reported errors to avoid oversized output.

## 24. Designing configuration error messages

A helpful error should answer:

- Which field is wrong?
- What value or type was received?
- What value was expected?
- Which file, line, key, or source had the error?
- Is there a fix or relevant documentation?

Example:

~~~text
Configuration error:
  key: server.port
  source: environment variable APP_SERVER_PORT
  expected: integer from 1 to 65535
  received type: string
  action: provide a valid port number
~~~

If the input contains a secret, do not print the raw value. You can display the key name, source, and data type, but sensitive contents must be redacted.

## 25. Do not let configuration errors turn into cryptic failures later

If invalid configuration is not caught at load time, errors can surface far from where they were introduced:

- The process starts successfully, yet the first request fails.
- A worker only fails when receiving a specific job type.
- A timer overflows after hours.
- A connection only fails when a TLS handshake is needed.
- An invalid cache configuration causes errors only under load.

Validate as early as possible, before opening ports, accepting requests, or creating significant side effects. However, environment checks may need to run after OS resources are initialized; design clear startup phases.

## 26. Fail-fast and safe fallback

Not every bad configuration needs the same handling:

- **Fail-fast:** halt startup if a required or security-critical setting is invalid.
- **Safe fallback:** use a defined, safe backup value if an optional setting is missing or unsupported.
- **Disable feature:** turn off an optional capability when a dependency is missing, if allowed by the product.
- **Degraded mode:** continue with reduced capacity and explicitly expose the status.

Do not use fallback to hide errors in fields like authentication, authorization, encryption, or data destinations. A weak default can turn a configuration mistake into a security vulnerability.

## 27. Security configuration and secrets

Secrets can include:

- Passwords.
- API tokens.
- Private keys.
- Database credentials.
- Signing keys.
- Certificate material.
- Connection strings containing credentials.

Principles:

- Do not hard-code secrets in source or images whenever avoidable.
- Do not write secrets into unprotected logs, error messages, traces, or crash dumps.
- Use a secret manager or platform-supported provisioning mechanism.
- Restrict secret read permissions following least privilege.
- Do not pass secrets on the command line if process lists or diagnostics can expose them.
- Have rotation and revocation procedures.
- Redact by key/path and data type, not solely by single variable names.

Validation can check that a secret is provided and properly shaped, but must not print its value to explain an error.

## 28. Environment variables and naming conventions

Environment variables are usually strings. Therefore, parse them according to the application's schema:

- Variable names have clear prefixes or namespaces.
- Variable-to-key mapping rules are documented.
- Booleans, durations, lists, and numbers have defined formats.
- Distinguish missing variables from empty-valued variables.
- Do not assume all environments share the same length limits or encodings.

Example:

~~~text
APP_SERVER_PORT=8080
APP_SERVER_TLS_ENABLED=true
APP_WORKERS=8
APP_READ_TIMEOUT=2500ms
~~~

These values must be parsed and validated against the contract; do not use raw strings from the environment directly as typed values.

## 29. Command-line arguments and configuration files

Command-line arguments often take high precedence in some applications, though this is not a universal rule.

When combining with files:

- Define precedence.
- Allow intentional overrides.
- Display effective configuration safely.
- Do not print secrets.
- Record the provenance of each value if needed.
- Avoid interpreting the same key differently between CLI and file parsers.

If the CLI accepts durations in one syntax while files use another, convert both into the same typed representation before merging.

## 30. Configuration snapshots and usage consistency

After loading and validating, a program can construct an immutable **configuration snapshot** for components to use.

Benefits:

- Components observe the exact same set of values.
- Avoids a request reading half old config, half new config.
- Easy to record config versions/revisions.
- Easy to test and roll back.
- Separates the parse/validate phase from the usage phase.

If configuration updates, a new snapshot can be built and its reference swapped atomically. In-flight requests can continue using the old snapshot per contract.

## 31. Hot reload and dynamic configuration

Hot reload enables changing certain settings while a process is running. However, not every field is safe to change:

- Log level can change immediately.
- Feature flags can update if supported by code.
- Connection pool size can change following a procedure.
- Listen address or port may require opening a new socket and shifting traffic.
- Memory layout, worker model, or security identity may require a restart.

### Safe reload procedure

1. Receive the new configuration.
2. Parse and validate the full snapshot.
3. Verify cross-field invariants and environment capabilities.
4. Prepare new resources if needed.
5. Publish the new snapshot at a synchronization point.
6. Transition components according to contract.
7. Reclaim old resources once no consumers remain.
8. If preparation fails, retain the old snapshot.

Do not overwrite individual fields in place while multiple threads are reading if that creates mixed states.

## 32. Immutable vs. mutable configuration

We can classify:

- **Startup-only configuration:** read only at startup, e.g., virtual memory layout or listener bind address in simple designs.
- **Reloadable configuration:** can change via snapshots, e.g., log levels or certain feature flags.
- **Dynamic operational state:** state changing continuously due to runtime activity, not necessarily configuration, e.g., in-flight request count or queue depth.

Do not confuse runtime metrics/state with configuration. Just because a value changes does not mean it belongs in a configuration service.

## 33. Schema versioning and configuration migration

Configuration schemas can evolve across versions:

- Renaming keys.
- Changing data types.
- Changing defaults.
- Splitting one field into multiple fields.
- Adding required fields.
- Removing old options.

An upgraded application may encounter old configuration files. Decide:

- Is reading old schemas supported?
- Is automatic migration provided?
- Are deprecated keys warned?
- Are unknown keys rejected?
- Is meaning preserved after migration?

Migrations must preserve semantics, not just rename keys. For example, changing a timeout unit from seconds to milliseconds without scaling the numeric value drastically alters behavior.

## 34. Unknown fields and typos

If a parser silently ignores unknown keys, typos can go unnoticed:

~~~text
server.read_timout = 5s
~~~

If the real key is read_timeout, the program may use the default and nobody realizes the intended setting was ignored.

Policies:

- **Strict:** reject unknown keys.
- **Warn:** accept with a warning.
- **Permissive:** ignore unknown keys to support forward compatibility.

Choose the policy based on configuration type. For security-critical or operational settings, strict validation prevents settings from being silently dropped. For formats extended by plugins, namespaces or extension mechanisms may be needed.

## 35. Duplicate keys and merge ambiguity

A file can accidentally contain the same key multiple times. A parser might:

- Take the first value.
- Take the last value.
- Report an error.
- Merge using custom rules.

If different parsers pick different rules, the exact same file can yield different effective configurations.

For critical configurations, reject duplicate keys or define behavior explicitly. Do not rely on file ordering unless the contract explicitly specifies it.

## 36. Configuration and locale/encoding

Machine-readable configs should have stable formatting:

- Defined encoding, typically UTF-8 when supported by the format.
- Locale-independent decimal separator.
- Clear timezone rules.
- Consistent boolean and enum representations.
- Do not use localized month/day names as machine data.

For example, the string 1,5 could mean one point five in one locale yet one thousand five hundred or an error in another. Using invariant formatting avoids environmental differences.

## 37. Testing configuration

Test across several categories:

### Valid configuration

- Minimal configuration.
- Full configuration.
- Valid boundary values.
- Multiple sources overriding according to precedence.

### Invalid configuration

- Syntax errors.
- Wrong types.
- Missing required fields.
- Disallowed null/empty values.
- Out-of-range values.
- Unknown enums.
- Cross-field conflicts.
- Duplicate/unknown keys.

### Environment failure

- Unreadable files.
- Port already in use.
- Insufficient memory/CPU quota.
- Unavailable dependencies.
- Expired or invalid certificates.

### Reload/migration

- Valid reload.
- Invalid reload must keep the old snapshot.
- Old schema migration.
- Rollback after new resource preparation fails.

## 38. Comprehensive example: configuring a service

Suppose a service has these options:

~~~text
server:
    host: "0.0.0.0"
    port: "8080"
    tls:
        enabled: true
        certificate: "/etc/service/server.crt"
        private_key: "<secret reference>"

workers:
    minimum: "2"
    maximum: "8"

request:
    timeout: "3s"
    max_body_size: "8MiB"
~~~

A configuration pipeline can:

1. Parse files and environment variables.
2. Merge according to published precedence.
3. Convert port/minimum/maximum to integers.
4. Parse timeout into a duration and body size into a byte count.
5. Verify port is in range, worker counts are positive, and minimum does not exceed maximum.
6. If TLS is enabled, verify certificate/private key are declared and readable.
7. Verify max body size fits the memory budget.
8. Create an immutable config snapshot.
9. Initialize listener, TLS context, and worker pool.
10. If a required step fails, halt startup with an error showing the clear key/source and without leaking secrets.

The strings in the example are merely source representations; components must not use them as typed values before parsing.

## 39. Workflow for diagnosing configuration errors

1. **Identify key:** which field caused the error?
2. **Identify source:** default, file, environment, CLI, or remote config?
3. **Check parse:** are file/format valid?
4. **Check type:** was the value converted to the expected type?
5. **Check range:** is the value within allowed bounds?
6. **Check semantics:** do fields conflict with each other?
7. **Check environment:** are permissions, paths, ports, devices, quotas, and dependencies satisfied?
8. **Check precedence:** which value won when multiple sources declared it?
9. **Check version:** do the schema/runtime understand this key and feature?
10. **Check redaction:** do logs/errors accidentally contain secrets?
11. **Check lifecycle:** is the config used at startup or reload? Which snapshot is active?
12. **Recover:** fix the source, re-validate, and publish a new snapshot safely.

## 40. Common misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Successful parsing means valid configuration." | Values must also satisfy types, ranges, semantics, and environment checks. |
| "All configuration values are strings." | Sources may be text, but applications need typed representations. |
| "The string false always parses as boolean false." | A defined boolean parser and format are required; truthiness can yield a different result. |
| "Missing, null, and empty are the same." | The three states can carry different semantics. |
| "Defaults always make a system safer." | Defaults can mask errors or pick unwanted endpoints/permissions. |
| "A correctly typed value needs no further checking." | Range and cross-field validations are still necessary. |
| "A syntactically valid path means a usable file." | Existence, permissions, resource type, and races at use time still apply. |
| "Parsing port as an integer is enough." | Range, bind permissions, and port conflicts must also be checked. |
| "Unknown keys can always be ignored." | Typos can cause critical settings to go unapplied. |
| "Reloading one field at a time is safe." | Consumers may observe mixed configs; publish consistent snapshots instead. |
| "Config errors can log raw values for easier debugging." | Secrets and sensitive data must be redacted. |
| "Every dependency connection failure is a parse error." | Syntax, validation, environment, and operational failures are separate categories. |

## 41. Self-check

**Question 1.** How does parsing differ from validation?

**Question 2.** Why can the number 90000 parse as an integer yet still be invalid as a port?

**Question 3.** How can missing, null, and empty carry different meanings?

**Question 4.** Why should truthiness not be used to parse booleans from environment variables?

**Question 5.** What kinds of errors does cross-field validation detect?

**Question 6.** Why can a successfully parsed path still be unusable?

**Question 7.** When multiple configuration sources set the same key, what must be defined?

**Question 8.** Why should hot reload publish a configuration snapshot?

**Question 9.** When TLS is configured as enabled but the certificate is missing, how should this be handled?

**Question 10.** Why should raw secret values not be printed in error messages?

### Suggested answers

1. Parsing converts a representation into a structure/value; validation checks whether the value satisfies type, range, semantic, and environment rules.
2. Because parsing as an integer only verifies the type; a port also has a valid protocol range.
3. Missing can trigger a default or report absence; null can indicate clearing/absence; empty is a provided empty value. The contract must specify each.
4. Because non-empty strings like "false" are usually truthy; a boolean parser with an explicit set of accepted values is required.
5. Conflicts or dependencies across multiple fields, such as TLS enabled without a certificate or minimum workers exceeding maximum.
6. The file might not exist, lack permissions, point to the wrong resource type, or change before opening.
7. Precedence, merge semantics, handling of null/lists/maps, and provenance of the effective value.
8. So all consumers observe a consistent configuration set, avoiding half-old/half-new states and supporting rollback.
9. Fail-fast if TLS is mandatory; clearly report the missing key without exposing private keys/secrets.
10. Because logs may be stored/shared widely; exposed secrets can be abused. Log only keys/sources and redacted status.

## 42. Key takeaways

When designing or diagnosing configuration, ask:

1. **What type is the value parsed into?** String, boolean, integer, duration, byte size, enum, path, or structure?
2. **What is the input state?** Missing, null, empty, or provided value?
3. **Is the value within range?** Is there overflow, wrong units, or inappropriate precision?
4. **Are fields mutually consistent?** Do TLS, timeouts, worker ranges, dependencies, and features conflict?
5. **Which source determines the final value?** Default, file, environment, CLI, or config service?
6. **Does the environment satisfy it?** Permissions, paths, ports, devices, quotas, and dependencies?
7. **Is the error safe to display?** Does it include location, key, expected type, and source while redacting secrets?
8. **How is configuration applied consistently?** Are startup snapshots, hot reload, versioning, and rollback clear?

Configuration must be parsed into typed values, checked for type, range, cross-field relationships, and environmental conditions before use. Missing, null, and empty must carry distinct semantics; defaults should only be used when safe and documented. Multiple configuration sources require clear precedence/merge rules. Hot reload should construct and validate a new snapshot before publishing consistently; errors must identify the key, source, and cause without leaking secrets.

For **the runtime of programs and software in general**, early and typed configuration validation prevents operational errors from surfacing late, protects resource boundaries, maintains consistent behavior across environments, and supports safe diagnostics when misconfigured.
