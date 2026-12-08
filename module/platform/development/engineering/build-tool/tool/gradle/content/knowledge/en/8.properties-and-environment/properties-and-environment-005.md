# Type Conversion, Default Values, and Validating Required Configuration in Gradle

## 1. Problem to Solve

In **Build Tool Gradle**, configuration typically comes from command-line flags, `gradle.properties`, Java system properties, and environment variables. Most external build inputs are represented as **strings**, even when their actual meaning is a number, boolean, mode, or path. For example:

```properties
appPort=8080
appMode=dev
featureEnabled=false
```

A reliable build must follow the right sequence: **identify the source → retrieve the value → decide a default when missing → convert to the target type → validate the allowed domain → report actionable errors**.

Common pitfalls:

- Using the string `'false'` in `if ('false')`: Groovy treats any non-empty string as true.
- Calling `Integer.parseInt('abc')` or `Integer.parseInt('999999999999999')`: number parsing failure.
- Setting a default only when a variable does not exist while forgetting the case where the user passes `-PappPort=` (present yet empty).
- Using `Boolean.parseBoolean('flase')`: Java silently returns false, turning a typo into a configuration decision.
- Requiring a deploy token as soon as Gradle configures the project, causing `help` or `test` to fail even though no deployment is needed.
- Printing tokens/secrets into error messages or CI logs to "debug".

This lesson uses **Gradle Groovy DSL** in `build.gradle`; examples are not written for `build.gradle.kts` (Kotlin DSL). Illustrative commands use the project's Gradle Wrapper.

## 2. Configuration Sources and Corresponding Read APIs

### 2.1. Distinguishing Project Properties, System Properties, and Environment Variables

| Source | How Value Is Supplied | API to Read Value |
| --- | --- | --- |
| Project property from CLI | `./gradlew help -PappPort=9090` | `providers.gradleProperty('appPort')` |
| Project property in `gradle.properties` | `appPort=8080` | `providers.gradleProperty('appPort')` |
| Project property via special system property | `-Dorg.gradle.project.appPort=9090` | `providers.gradleProperty('appPort')` |
| Project property via convention environment variable | `ORG_GRADLE_PROJECT_appPort=9090` | `providers.gradleProperty('appPort')` |
| Ordinary Java system property | `-Dapp.port=9090` | `providers.systemProperty('app.port')` |
| Ordinary environment variable | `APP_PORT=9090` | `providers.environmentVariable('APP_PORT')` |

**Important:** `-PappPort=9090` is not equivalent to `-DappPort=9090`. The `-P` flag creates a **project property**. The `-D` flag creates a **Java system property**. Use the `org.gradle.project.` prefix if you intentionally pass a project property via `-D`.

For build-level project properties, `providers.gradleProperty()` searches sources in the precedence order documented by Gradle: `-P` → system property `org.gradle.project.*` → environment `ORG_GRADLE_PROJECT_*` → `gradle.properties` in Gradle User Home → `gradle.properties` at the build root → `gradle.properties` in the Gradle installation. Therefore the command:

```bash
./gradlew help -PappPort=9090
```

overrides `appPort=8080` in `gradle.properties`. Do not assume any precedence between `APP_PORT` and `appPort` unless you explicitly define how to combine them: those are **two keys in two different sources**.

`providers.gradleProperty('name')` reads only **build-level Gradle properties**; it does not automatically read all dynamically assigned `ext`/extra properties or subproject `gradle.properties` files. `project.findProperty('name')` is `Project`'s dynamic lookup API, which has a different scope and may return an `Object` rather than a `String`. For configuration supplied by whoever invokes the build, use the Provider API to preserve laziness and source clarity.

### 2.2. Regarding Secrets

Deployment tokens, passwords, and private keys should not be committed in the repository's `gradle.properties`. CI should supply them via a secret store as environment variables, such as `APP_DEPLOY_TOKEN`. Use `providers.environmentVariable('APP_DEPLOY_TOKEN')` to read them when needed; **never print secret values** to the terminal, exceptions, report files, or Gradle debug output. When configuring repository authentication, prefer Gradle's dedicated credentials APIs.

## 3. Provider: A Value That May Not Be Supplied Yet

Gradle's `providers.gradleProperty('appPort')` creates a `Provider<String>` — a read-only value source that can be **present or absent**, allowing resolution to be deferred until needed.

| Method | Meaning |
| --- | --- |
| `isPresent()` | Indicates whether the Provider has a value. |
| `get()` | Retrieves the value; throws an exception when no value is present. |
| `getOrNull()` | Retrieves the value, or `null` if absent. |
| `getOrElse(defaultValue)` | Retrieves the **value immediately at call time**; returns default if missing. |
| `orElse(defaultValue)` | Returns a **new Provider** with a fallback, still attachable lazily to another task. |
| `map { ... }` | Transforms data into a new type when the Provider is requested. |
| `flatMap { ... }` | Transforms into another Provider (used when depending on another Provider). |

Example:

```groovy
def rawPort = providers.gradleProperty('appPort')  // Provider<String>
def withDefault = rawPort.orElse('8080')            // Provider<String>
def typedPort = withDefault.map { String text ->
    Integer.parseInt(text.trim())                   // Provider<Integer>
}
```

These three lines merely **build a Provider chain**. To obtain the actual integer, call `typedPort.get()` or wire the Provider into a task's `Property<Integer>`. Holding onto the Provider avoids evaluating all configuration immediately while Gradle loads the build script.

### 3.1. "No Value" Differs from "Empty Value"

Consider `appPort`:

- **Not declared** in any source: `rawPort.isPresent()` is false; `orElse('8080')` uses the default.
- **Declared as `-PappPort=`**: the property **is present** with an empty string. `orElse('8080')` does not replace `''`; the parser must decide whether empty is an error or a valid case.
- **Declared as `-PappPort=abc`**: the property is present but malformed; the error is caught during type conversion/validation.

Therefore defaults should serve **the missing case**, while invalid data must be handled by **validation**. Do not erase configuration errors with unconditional fallbacks.

### 3.2. `Provider` and `Property`

`Provider<T>` only supplies a value. `Property<T>` is a configurable Provider supporting `set(...)` and `convention(...)`. In a custom Gradle task, declaring typed inputs such as `Property<Integer>` helps Gradle understand the type and manage inputs.

Example **illustrating code inside the configuration of a task that already has a `Property<Integer>` named `port`**:

```groovy
port.convention(
    providers.gradleProperty('appPort')
        .orElse('8080')
        .map { Integer.parseInt(it.trim()) }
)
// An explicit configuration can override the convention value:
port.set(9090)
```

`convention` acts as the default for the `Property`; `set` is an explicitly configured choice that overrides with the new value. This snippet is **API illustration code**, not a standalone build script, because `port` must be declared on a typed task/extension.

## 4. Converting Strings to Integers with Validation

### 4.1. Type Conversion Differs from Valid Value Verification

The string `'8080'` must be parsed before being used as a number:

```groovy
String raw = ' 9090 '
int port = Integer.parseInt(raw.trim())
assert port == 9090
```

There are at least **two independent errors**:

1. **Malformed format:** `abc`, `12.5`, `''`, or a numeric string exceeding `Integer` range. Java's `Integer.parseInt` throws `NumberFormatException`.
2. **Outside business domain:** `0`, `-1`, `65536` may parse successfully, yet are invalid if representing a network port number (example domain: 1–65535).

A two-layer protective parser:

```groovy
def parsePort = { String raw ->
    String text = raw.trim()
    if (!(text ==~ /[0-9]+/)) {
        throw new GradleException(
            "appPort must be an integer 1..65535; got '${text}'"
        )
    }
    int value
    try {
        value = Integer.parseInt(text)
    } catch (NumberFormatException cause) {
        throw new GradleException('appPort exceeds Integer range', cause)
    }
    if (value < 1 || value > 65535) {
        throw new GradleException('appPort must be within 1..65535')
    }
    value
}

assert parsePort(' 9090 ') == 9090
```

The regex `==~ /[0-9]+/` requires **the entire** string to consist of digits, so `-1` and `+1` are rejected under this policy. For retry counts, timeouts, or percentages, the allowed range may differ; define dedicated validation for each property.

## 5. Safely Converting Strings to Booleans

In Groovy, a non-empty string evaluates to **true** when used as a condition:

```groovy
String text = 'false'
assert (text ? true : false) == true
assert Boolean.parseBoolean(text) == false
```

Both `Boolean.parseBoolean('maybe')` and `Boolean.parseBoolean('flase')` return `false`, so **do not rely on `parseBoolean` alone** if you need to catch configuration typos. Define an explicit policy accepting only `true`/`false`:

```groovy
def parseStrictBoolean = { String raw ->
    String text = raw.trim().toLowerCase(Locale.ROOT)
    if (!(text in ['true', 'false'])) {
        throw new GradleException(
            'featureEnabled only accepts true or false'
        )
    }
    text == 'true'
}
assert parseStrictBoolean(' TRUE ') == true
assert parseStrictBoolean('false') == false
```

If a project wants to support `yes/no` or `1/0`, publish that allowed set explicitly and parse it deliberately. Never silently treat everything other than `true` as `false`. Do not write `if (project.findProperty('featureEnabled'))` directly: if the result is the string `'false'`, the `if` branch still executes.

## 6. Converting by Allowed Value Set and Other Types

### 6.1. Accepting Only Allowed Modes

```groovy
def parseMode = { String raw ->
    String mode = raw.trim().toLowerCase(Locale.ROOT)
    if (!(mode in ['dev', 'test', 'prod'])) {
        throw new GradleException(
            'appMode only accepts dev, test, or prod'
        )
    }
    mode
}

assert parseMode(' PROD ') == 'prod'
```

The normalized type can be a `String` or a predefined enum. For case-sensitive IDs, tokens, and paths, do not arbitrarily call `toLowerCase` or `trim` unless permitted by policy.

### 6.2. Other Conversions

| Target Type | Sample Handling | Pitfalls to Avoid |
| --- | --- | --- |
| `Long` | `Long.parseLong(raw.trim())` | Invalid string or value too large. |
| `BigDecimal` | `new BigDecimal(raw.trim())` | Decimal separator and locale-specific formatting. |
| List | `raw.split(',').collect { it.trim() }` | Empty items, duplicates, commas inside values. |
| Relative file | `layout.projectDirectory.file(relativePath)` | Need to decide which paths are accepted. |
| Output directory | `layout.buildDirectory.dir('reports')` | Keep Gradle's Provider rather than concatenating paths manually. |

Types like `DirectoryProperty`, `RegularFileProperty`, `ListProperty<T>`, and `MapProperty<K,V>` provide lazy evaluation and built-in input tracking; do not force them into plain `String` or `List` when Gradle's API provides a typed model.

## 7. Default Values: Missing, Empty, or Falsey?

A property can fall into one of three categories:

- **Optional with a default:** if `appMode` is not supplied, it becomes `dev`.
- **Optional without a default:** for instance, an absent `reportLabel` means "omit label".
- **Required:** missing or whitespace-only must throw an error when the feature needing that property runs.

Common lazy syntax:

```groovy
def modeProvider = providers.gradleProperty('appMode').orElse('dev')
def retryProvider = providers.gradleProperty('retryCount').orElse('3')
    .map { Integer.parseInt(it.trim()) }
```

`orElse` returns a `Provider`; `getOrElse('dev')` returns a `String` at call time. Whenever you can pass a `Provider` directly to a task/extension, use `orElse` and defer `get` until needed.

**Groovy Elvis operator `?:` trap:** `value ?: fallback` selects `fallback` whenever `value` is falsey — which can be `null`, `false`, `0`, or `''`. If a retry count of `0` is valid, or a user explicitly sets a boolean flag to `false`, Elvis can wipe out their intent. Use Elvis only when you **genuinely want every falsey value treated as missing**. `Provider.orElse` triggers when the Provider is absent, without swallowing `false` or empty strings.

## 8. Validating Required Configuration and Error Messages

Validation should distinguish clearly among:

- **Missing:** Provider has no value.
- **Blank:** has a value, yet `trim().isEmpty()`.
- **Malformed:** format cannot be converted to the target type.
- **Out-of-range:** valid type, outside the business domain.
- **Conflicting:** two properties cannot simultaneously hold their given values.

Example where a deploy token is required only for deployment tasks:

```groovy
def tokenProvider = providers.environmentVariable('APP_DEPLOY_TOKEN')

tasks.register('checkDeploySettings') {
    doLast {
        String token = tokenProvider.getOrNull()
        if (token == null || token.trim().isEmpty()) {
            throw new GradleException(
                'Missing APP_DEPLOY_TOKEN: provide this environment variable when deploying'
            )
        }
        logger.quiet('Required deploy configuration: OK')
    }
}
```

If the token is blank or missing, Gradle fails with a message naming the key and the corrective action. When a valid token is provided, the task output is:

```text
Required deploy configuration: OK
```

**When to read and validate?** For a token used only during deployment, validate inside the deploy task or a dedicated check task. That way `./gradlew help` and `./gradlew test` are not blocked by a missing token. For configuration required by the entire plugin/build, failing fast during the configuration phase with a clear message can be appropriate. Do not validate variables for every environment on every single build.

In real Gradle plugins/tasks, prefer `Property<T>` and declare inputs with `@Input`/`@InputFile` when appropriate so Gradle understands task data, incremental builds, and the configuration cache. Avoid accessing `project` or scanning all variables from `System.getenv()` inside a task action; use `providers.environmentVariable('KEY')` to specify the exact source. Never include secret values in exceptions or logs; keep cache policies in mind when handling secrets.

## 9. Complete Runnable Gradle Groovy DSL Example

Create a dedicated practice project with a Gradle Wrapper and place this entire code in **`build.gradle`**, not `build.gradle.kts`. The example uses core Gradle APIs and requires no third-party plugins.

```groovy
import java.util.Locale
import org.gradle.api.GradleException

def portProvider = providers.gradleProperty('appPort')
    .orElse('8080')
    .map { String raw ->
        String text = raw.trim()
        if (!(text ==~ /[0-9]+/)) {
            throw new GradleException(
                "appPort must be an integer 1..65535; got '${text}'"
            )
        }
        int port
        try {
            port = Integer.parseInt(text)
        } catch (NumberFormatException cause) {
            throw new GradleException('appPort exceeds Integer range', cause)
        }
        if (port < 1 || port > 65535) {
            throw new GradleException('appPort must be within 1..65535')
        }
        port
    }

def modeProvider = providers.gradleProperty('appMode')
    .orElse('dev')
    .map { String raw ->
        String mode = raw.trim().toLowerCase(Locale.ROOT)
        if (!(mode in ['dev', 'test', 'prod'])) {
            throw new GradleException(
                'appMode only accepts dev, test, or prod'
            )
        }
        mode
    }

def featureProvider = providers.gradleProperty('featureEnabled')
    .orElse('false')
    .map { String raw ->
        String value = raw.trim().toLowerCase(Locale.ROOT)
        if (!(value in ['true', 'false'])) {
            throw new GradleException(
                'featureEnabled only accepts true or false'
            )
        }
        value == 'true'
    }

def deployTokenProvider =
    providers.environmentVariable('APP_DEPLOY_TOKEN')

tasks.register('inspectSettings') {
    doLast {
        logger.quiet("appMode=${modeProvider.get()}")
        logger.quiet("appPort=${portProvider.get()}")
        logger.quiet("featureEnabled=${featureProvider.get()}")
    }
}

tasks.register('checkDeploySettings') {
    doLast {
        String token = deployTokenProvider.getOrNull()
        if (token == null || token.trim().isEmpty()) {
            throw new GradleException(
                'Missing APP_DEPLOY_TOKEN: provide this environment variable when deploying'
            )
        }
        logger.quiet('Required deploy configuration: OK')
    }
}
```

The Providers are created outside the tasks to express configuration sources lazily. Each `doLast` resolves values only when its task runs. This is a learning example; for production tasks with cacheable outputs, use a custom task with typed input properties.

### 9.1. Running with Default Values

With no `appPort`, `appMode`, or `featureEnabled` in any configuration source, run:

```bash
./gradlew -q inspectSettings --console=plain
```

Output printed by the task:

```text
appMode=dev
appPort=8080
featureEnabled=false
```

`-q` is equivalent to `--quiet`. Because the code uses `logger.quiet`, the three lines still print even though Gradle was asked to reduce logging.

### 9.2. Overriding with `-P`

```bash
./gradlew -q inspectSettings --console=plain \
  -PappMode=prod -PappPort=9090 -PfeatureEnabled=true
```

Task output:

```text
appMode=prod
appPort=9090
featureEnabled=true
```

On PowerShell:

```powershell
.\gradlew.bat -q inspectSettings --console=plain -PappMode=prod -PappPort=9090 -PfeatureEnabled=true
```

Similarly, you can put these properties in `gradle.properties` if appropriate for your project policy. If a property appears in both a file and `-P`, the CLI flag takes precedence.

### 9.3. Testing Invalid Inputs

Run **each command individually**:

```bash
./gradlew -q inspectSettings -PappPort=abc --console=plain
./gradlew -q inspectSettings -PappPort=65536 --console=plain
./gradlew -q inspectSettings -PappMode=unknown --console=plain
./gradlew -q inspectSettings -PfeatureEnabled=maybe --console=plain
./gradlew -q inspectSettings -PappMode= --console=plain
```

All are designed to **fail (non-zero exit code)**. Corresponding validation messages:

```text
appPort must be an integer 1..65535; got 'abc'
appPort must be within 1..65535
appMode only accepts dev, test, or prod
featureEnabled only accepts true or false
appMode only accepts dev, test, or prod
```

These are **the exception messages produced by the script**, not Gradle's full stderr output. Gradle will also print `FAILURE: Build failed with an exception.` and the task name. `-PappMode=` is present yet empty, so it does **not** default to `dev`.

### 9.4. Requiring a Token When Running the Related Task

When `APP_DEPLOY_TOKEN` is unset:

```bash
./gradlew -q checkDeploySettings --console=plain
```

The task fails with the message:

```text
Missing APP_DEPLOY_TOKEN: provide this environment variable when deploying
```

Test with a demo value **that is not a real secret** on Linux/macOS:

```bash
APP_DEPLOY_TOKEN=local-test-only ./gradlew -q checkDeploySettings --console=plain
```

On Windows PowerShell:

```powershell
$env:APP_DEPLOY_TOKEN = 'local-test-only'
.\gradlew.bat -q checkDeploySettings --console=plain
Remove-Item Env:APP_DEPLOY_TOKEN
```

Task output when the token is non-blank:

```text
Required deploy configuration: OK
```

Never place real tokens in command lines that enter history or public logs. Supply secrets via a CI secret store. `help` does not invoke the deploy check task, so no token is needed to list tasks or view help information.

## 10. Conditional Requirements Depending on Another Option

Sometimes a property is required only if another property is enabled:

- `publishEnabled=true` requires a valid `repositoryUrl`.
- `integrationTests=true` requires `testEndpoint`.
- `appMode=prod` may be disallowed alongside `debugEnabled=true`.
- A retry value of `0` may be valid and must not be replaced with a fallback via `?:`.

Cross-property validation example:

```groovy
def validatePublishing = { boolean enabled, String url ->
    if (enabled && (url == null || url.trim().isEmpty())) {
        throw new GradleException(
            'publishEnabled=true requires a non-empty repositoryUrl'
        )
    }
}
```

This is a **standalone validation closure** that must be called where parsed `enabled` and `url` values are available. Do not apply it to every task if only the publish task requires those values. For real URLs, also validate scheme, host, and allowed connection policies where appropriate.

A good error message states **the key name, expectation, non-sensitive value or valid range, and how to supply it**. For secrets, mention only the missing key—never echo the value the user entered.

## 11. Common Mistakes and How to Avoid Them

| Mistake | Cause | Solution |
| --- | --- | --- |
| `if ('false')` enters the true branch | Non-empty strings are truthy. | Parse booleans explicitly. |
| `Boolean.parseBoolean('flase')` fails silently | Java returns false for any text other than true. | Accept only `true`/`false`; fail on anything else. |
| `Provider.get()` fails when property is missing | No value present. | Use fallback for optional; clear error message for required. |
| `-PappMode=` does not use default | Empty string is still considered present. | Validate blank values and throw an error. |
| `'80.5'` or huge number fails to parse | Not a valid `Integer`. | Validate format and catch `NumberFormatException`. |
| Port `65536` parses cleanly | Outside application domain. | Validate range `1..65535`. |
| `value ?: default` drops `0`/`false` | Elvis treats falsey values as missing. | Use Provider `orElse` or explicit null check. |
| Missing deploy token breaks `help` | Checking required values too early. | Validate only in the task that needs the token. |
| `-DappPort=9090` does not change `gradleProperty('appPort')` | Ordinary system property differs from project property. | Use `-PappPort` or `org.gradle.project.` prefix. |
| `ext.foo` does not appear in `gradleProperty('foo')` | `gradleProperty` queries build-level properties. | Use the matching API for the source. |
| Token appears in CI log | Printing secret value while debugging. | Log only check status and missing variable name. |
| Calling `get()` at configuration time for every task | Reading data early that only a specific task needs. | Keep as a Provider until needed; wire to typed property. |

## 12. Self-Check Exercises

**Exercise 1 — Defaults:** remove all source properties and run `inspectSettings`. Explain why it prints `dev/8080/false`. Try `-PappPort=` and explain why it does not fall back.

**Exercise 2 — Integers:** try `-PappPort=0`, `-PappPort=65535`, `-PappPort=65536`, and `-PappPort=abc`. Distinguish unparseable input from parseable-yet-out-of-range input.

**Exercise 3 — Booleans:** compare `if ('false')` with a strict parser. Predict the output when running `-PfeatureEnabled=FALSE` and `-PfeatureEnabled=maybe`.

**Exercise 4 — Sources:** compare `-PappPort=9090`, `-Dorg.gradle.project.appPort=9090`, `-Dapp.port=9090`, and `APP_PORT=9090`. Which API reads each case?

**Exercise 5 — Required values:** run `checkDeploySettings` before and after supplying the test environment variable `APP_DEPLOY_TOKEN`. Verify no token value is printed.

**Exercise 6 — Dependencies:** design the rule `publishEnabled=true` requires a valid `repositoryUrl`. Why should you avoid validating the repository URL when only running `help`?

**Key answers to grasp:** `Provider.orElse` replaces only when **absent**; `getOrElse` returns a concrete value immediately; the text `'false'` is still truthy in Groovy; valid type parsing does not imply valid domain; required checks should happen when the task consuming the value runs.

## 13. Official Documentation

- Gradle Build Environment Configuration: https://docs.gradle.org/current/userguide/build_environment.html
- Gradle Properties and Providers: https://docs.gradle.org/current/userguide/properties_providers.html
- Gradle Lazy Configuration: https://docs.gradle.org/current/userguide/lazy_configuration.html
- Gradle Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
- Gradle `Provider<T>` API: https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Provider.html
- Java `Integer.parseInt`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Integer.html
- Java `Boolean.parseBoolean`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Boolean.html

**Knowledge takeaway:** read configuration from the right source via Providers, define intentional defaults, parse explicitly, and validate both the business domain and the presence of required values at the right time.
