# Filtering Environment Variables in Resources and Preventing Secret Leaks in Gradle

## 1. The Problem: A Build-Time Filtered Resource Can Become Public Data

In Gradle, `src/main/resources` typically contains configuration files, text templates, images, public certificates, messages, schemas, and application resources loaded via the classpath. The `processResources` task copies these files into output; in a typical Java project, they end up inside the JAR, application distribution, Docker image, or CI-stored artifacts.

One legitimate need is substituting **public** environment variables into resources at build time. For example:

- `PUBLIC_LABEL=Staging Demo` to set a display name in `app.properties`.
- `PUBLIC_BUILD_CHANNEL=beta` to label a pre-release artifact.
- `PUBLIC_DOCS_URL=https://docs.example.org` to place a public URL into HTML or resource metadata.

However, a dangerous practice is substituting **secrets** through the exact same path:

- `DB_PASSWORD`, `API_TOKEN`, `PRIVATE_KEY`, `CLOUD_SECRET_ACCESS_KEY`.
- Production passwords, CI access tokens, refresh tokens, repository credentials.
- Connection strings embedding usernames/passwords or URLs with embedded tokens.

**Core principle:** If a value is substituted into a resource at build time, assume it can be **retained inside the artifact** and read by anyone allowed to download that artifact. A JAR is just an archive format; a `.properties` file inside it is not encrypted simply because it sits inside a `.jar`.

This lesson explains the `processResources` flow, how to use `providers.environmentVariable` and `CopySpec.expand` appropriately, declaring inputs so Gradle tracks changes, designing "build once, deploy many" pipelines, and the boundaries to maintain so **secrets never enter resources, logs, caches, or artifacts**.

## 2. Java Resource Flow in Gradle

A project applying `java` or `application` typically follows this flow:

```text
src/main/resources/
    |
    +-- app.properties.template  (input template)
    +-- messages.txt             (static file)
    |
    v
:processResources (specialized Copy task)
    |
    +-- copies, renames, expands template if configured
    |
    v
build/resources/main/
    |
    +-- app.properties           (rendered resource)
    +-- messages.txt
    |
    +-------------------+
                        |
                        v
                 :classes / :jar
                        |
                        v
                  app JAR / distribution
                        |
                        v
              Java ClassLoader reads resource
```

Depending on plugins, tasks, and packaging, the final output path may vary. What matters is that **processed resources do not stay solely on the developer's machine**: they can enter shared deliverables.

Terms to keep distinct:

| Component | Meaning |
| --- | --- |
| `src/main/resources` | Project resource sources |
| `processResources` | Task processing/copying resources for the `main` source set |
| `ProcessResources` | Gradle task type supporting `CopySpec` operations |
| `filesMatching(...)` | Restricts processing to files matching a pattern |
| `expand(...)` | Expands templates using provided variables |
| `build/resources/main` | Processed resource output in standard Java layouts |
| `jar` | Packages classes and resources into a JAR artifact |
| `ClassLoader.getResourceAsStream(...)` | Reads a resource from the classpath at runtime |

**Do not confuse Java compilation with resource filtering.** `compileJava` processes `.java` source code; `processResources` handles resource files. `jar` consumes outputs from both. Java code can compile cleanly while the JAR still carries a secret if the build injected that secret into a resource.

## 3. Three Categories of Data and Where They Should Live

Before calling `System.getenv` in a build script, classify the data.

| Data category | Example | Embed in resource/JAR? | Recommended approach |
| --- | --- | --- | --- |
| Public, non-sensitive | App name, beta channel, public docs URL | Possibly, if per-environment artifacts are acceptable | Filter via `processResources` with an allowlist |
| Non-secret environment config that changes frequently | Internal hostname without credentials, deploy feature flag | Policy-dependent, usually better read at runtime | Runtime environment/config injection |
| Secrets or credentials | DB password, access token, private key | **No** | Secret manager or appropriate runtime environment/volume/identity |

Even non-secret values can be internal data not meant for publication: admin hostnames, staging endpoints, internal paths, or customer IDs. **A variable name prefixed with `PUBLIC_` does not prove it is safe.** Values must be classified and approved for publication.

If a build produces an artifact deployed to staging and then production, baking hostnames/environments into the artifact breaks **build once, deploy many**. Whenever possible, build one artifact and supply environment configuration **when the application starts**.

## 4. Gradle API for Environment Variables: `Provider` Instead of Ad-Hoc Reads

Gradle provides `ProviderFactory.environmentVariable(name)`. In Kotlin DSL:

```kotlin
val publicLabel = providers.environmentVariable("PUBLIC_LABEL")
    .orElse("Gradle resources")
```

`publicLabel` is a `Provider<String>`, not an eagerly resolved `String` in all cases. This lets Gradle manage the input value and work cleanly with lazy configuration.

Groovy DSL equivalent:

```groovy
def publicLabel = providers.environmentVariable('PUBLIC_LABEL')
    .orElse('Gradle resources')
```

### 4.1. Why Not Call `System.getenv(...)` Everywhere in Build Scripts?

Java syntax can still read environment variables:

```kotlin
val label = System.getenv("PUBLIC_LABEL") ?: "Gradle resources"
```

In modern Gradle, however, `providers.environmentVariable(...)` is usually preferable because it wires cleanly into task inputs and represents a managed value source. Calling `System.getenv` directly during configuration does not always break immediately, yet **it does not automatically establish a clear task input/output relationship**.

An example unsafe for build correctness:

```kotlin
tasks.named("processResources") {
    doLast {
        println(System.getenv("PUBLIC_LABEL"))
    }
}
```

This snippet neither filters resources, prints data to the console, nor reads the value in a controlled manner. It serves strictly to illustrate **what not to do**, not a runnable example. Changing the environment variable leaves nothing in that code modeling the resource template or output validity.

### 4.2. `orElse` Does Not Mask Secrets

`orElse("Gradle resources")` only supplies a fallback when the provider has no value. It **does not encrypt**, **does not redact logs**, and **does not validate input safety**. For sensitive credentials, a weak or empty fallback can cause dangerous behavior. Never place a fake `"default-token"` in source code and treat it as a secret-management strategy.

### 4.3. Do Not Read All Environment Variables

Read only **approved variable names**:

```kotlin
providers.environmentVariable("PUBLIC_LABEL")
```

Avoid capturing the entire environment and passing it into templates:

```kotlin
// DANGEROUS: bad example, do not use.
val everyEnvironmentVariable = System.getenv()
```

Although a program can read that map, passing the entire environment into `expand` or `filter` risks exposing CI tokens, cloud credentials, internal `PATH` details, or other sensitive variables.

## 5. What `expand` Does and Which Files to Restrict It To

`ProcessResources` is a copy-based task; it supports configurations like `CopySpec`. `expand(mapOf(...))` substitutes placeholders in a source text file according to a mapping.

Template file:

```properties
app.title=${label}
```

With mapping `label = "Gradle resources"`, result:

```properties
app.title=Gradle resources
```

Key points to remember:

- `expand` supports Groovy template syntax, not merely plain string find-and-replace.
- Apply filters only to text files intended for rendering; never run templates over images, JARs, certificates, or binary resources.
- `filesMatching("app.properties.template")` restricts the action to the matching file instead of every resource.
- The original file can be renamed to `app.properties` during copying.
- If input contains newlines, `=`, backslashes, `$`, or complex template expressions, `.properties` output can break or carry unintended content.
- **Never treat untrusted templates** as places to execute arbitrary expressions; allow only reviewed templates in source.

For a simple display label, we can enforce a safe ASCII character allowlist. For general data (URLs, Unicode, JSON, YAML), apply **proper escaping/serialization for the target format**; `expand` is not an automatic security encoder for every file format.

## 6. Complete Example: Java 17 + Gradle Kotlin DSL, Filtering Only Public Values

This project runs with no external libraries, requiring only JDK 17 and a compatible Gradle version. `PUBLIC_LABEL` may be set or unset; the example **never reads tokens/passwords**.

### 6.1. File Tree

```text
safe-resources-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       └── Main.java
        └── resources/
            └── app.properties.template
```

**File `settings.gradle.kts`:**

```kotlin
rootProject.name = "safe-resources-lab"
```

**File `src/main/resources/app.properties.template`:**

```properties
app.title=${label}
```

**File `build.gradle.kts`:**

```kotlin
plugins {
    application
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

application {
    mainClass.set("demo.Main")
}

// Read only a single approved public variable.
val publicLabel = providers.environmentVariable("PUBLIC_LABEL")
    .orElse("Gradle resources")
    .map { raw ->
        // Do not pass arbitrary input into .properties / Groovy template syntax.
        require(raw.matches(Regex("[A-Za-z0-9 ._-]{1,60}"))) {
            "PUBLIC_LABEL must be 1..60 safe ASCII characters"
        }
        raw
    }

// ProcessResources is the task copying resources for the main source set.
tasks.named<org.gradle.language.jvm.tasks.ProcessResources>("processResources") {
    // Gradle tracks changes to the public value in task inputs.
    inputs.property("publicLabel", publicLabel)

    // Transform only one specific template, do not scan all resources.
    filesMatching("app.properties.template") {
        name = "app.properties"
        expand(mapOf("label" to publicLabel.get()))
    }
}
```

**File `src/main/java/demo/Main.java`:**

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                     Main.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException("Resource app.properties not found");
            }
            properties.load(input);
        }

        System.out.println(properties.getProperty("app.title"));
    }
}
```

### 6.2. Build Commands and Default Stdout

If the project already has a Gradle Wrapper, use the Wrapper. If creating a new directory without one, you need a compatible installed Gradle version to generate the Wrapper once:

```bash
gradle wrapper
```

On Linux/macOS:

```bash
./gradlew --quiet run
```

On Windows PowerShell:

```powershell
.\gradlew.bat --quiet run
```

When `PUBLIC_LABEL` is unset, stdout **printed by `Main.main`** is:

```text
Gradle resources
```

This is application output; Gradle may print additional logs in specific environments. `Properties.load(InputStream)` reads files according to the `.properties` specification. Because the example restricts the label to ASCII, complex Unicode encoding requirements do not arise.

### 6.3. Changing the Public Value via Environment

Linux/macOS:

```bash
PUBLIC_LABEL="Staging Demo" ./gradlew --quiet run
```

Windows PowerShell:

```powershell
$env:PUBLIC_LABEL = "Staging Demo"
.\gradlew.bat --quiet run
Remove-Item Env:PUBLIC_LABEL
```

Stdout:

```text
Staging Demo
```

No edits to `src/main/resources/app.properties.template` are needed. The value is read from the environment when `processResources` runs.

**Note:** if you run Gradle in offline mode, this task can still run once Gradle and the toolchain are ready because the example requires no remote libraries. However, an undownloaded Gradle Wrapper or missing JDK 17 toolchain may still require setup outside the example.

### 6.4. Inspecting Processed Output

After a build:

```bash
./gradlew --quiet processResources
```

Inspect:

```bash
cat build/resources/main/app.properties
```

Or PowerShell:

```powershell
Get-Content build\resources\main\app.properties
```

Default value:

```properties
app.title=Gradle resources
```

When `PUBLIC_LABEL="Staging Demo"` is supplied, output is:

```properties
app.title=Staging Demo
```

That is a **resource written to disk**. Even though we intentionally used a non-sensitive value, it demonstrates why `DB_PASSWORD` must never be substituted the same way.

### 6.5. Inspecting the Resource Inside the JAR

Run:

```bash
./gradlew --quiet jar
jar tf build/libs/safe-resources-lab.jar
```

Look for path:

```text
app.properties
```

For standard `jar` project/version setups, the default JAR name derives from the project name and version if set; no version is declared in the example, so the path above is the default expectation. If a project configures custom archive naming, inspect the actual JAR name in `build/libs`.

Key point: `app.properties` does not merely sit in `build/resources/main`; it enters the JAR artifact. Anyone possessing the JAR can unpack and read the resource, so **never substitute real secrets into this template**.

### 6.6. Testing the Allowlist

Linux/macOS:

```bash
PUBLIC_LABEL='line1=line2' ./gradlew processResources
```

Or PowerShell:

```powershell
$env:PUBLIC_LABEL = "line1=line2"
.\gradlew.bat processResources
Remove-Item Env:PUBLIC_LABEL
```

The value contains `=`, failing the allowlist, so the build is expected to fail with message:

```text
PUBLIC_LABEL must be 1..60 safe ASCII characters
```

This is **fail-closed** behavior for public data allowed into `.properties`. The message does not echo the input value; if an input were sensitive, printing raw values in exceptions would leak it into logs.

### 6.7. Why Declare `inputs.property(...)`?

In the example:

```kotlin
inputs.property("publicLabel", publicLabel)
```

`processResources` depends on the validated `PUBLIC_LABEL` value. Declaring the input lets Gradle compute task state from necessary data so changing the public value regenerates the resource output properly.

Reading an environment value only inside a runtime closure without **representing it as an input** can cause false `UP-TO-DATE` outcomes or reuse stale outputs in untracked configurations.

Do not do that with a **secret** and conclude security is solved. Registering `inputs.property("dbPassword", secretProvider)` can push the value or traces into fingerprinting/caching/diagnostics depending on configuration. For real secrets, prefer **not embedding them into task outputs** in the first place.

### 6.8. Scope Limits of the Example

This example intentionally solves only **one public value with a restricted character set**. It is not a general YAML/JSON rendering engine, does not handle arbitrary Unicode, does not escape complex URLs, and is not designed to store secrets.

If a project needs newlines, `:`, `=`, quotes, backslashes, or Unicode, use proper serialization for the target file format. Never loosen a regex indiscriminately and assume `expand` always preserves semantics.

## 7. Groovy DSL Equivalent for Java Projects

The exact same model can be written in `build.gradle` (Groovy DSL):

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

def publicLabel = providers.environmentVariable('PUBLIC_LABEL')
    .orElse('Gradle resources')
    .map { raw ->
        if (!(raw ==~ /[A-Za-z0-9 ._-]{1,60}/)) {
            throw new GradleException(
                'PUBLIC_LABEL must be 1..60 safe ASCII characters'
            )
        }
        return raw
    }

tasks.named('processResources', ProcessResources) {
    inputs.property('publicLabel', publicLabel)

    filesMatching('app.properties.template') {
        name = 'app.properties'
        expand([label: publicLabel.get()])
    }
}
```

This is an **alternative** to `build.gradle.kts`, not a file to run alongside it. `settings.gradle`, Java, and resource templates follow the corresponding DSL filenames; Java code and `app.properties.template` remain unchanged.

Note that Groovy's `==~` regex operator matches the full string, equivalent in intent to Kotlin's `Regex.matches`. Provider reads and input declarations share the same model; only DSL syntax differs.

## 8. `processResources`, `Copy`, `Sync`, and Potential Leak Paths

Resource filtering does not occur solely in `processResources`. Gradle has `Copy`, `Sync`, other source sets, and artifact-packaging plugins. Unsafe operations can occur in:

- `processResources` of Java/Kotlin JVM projects.
- `Copy` tasks assembling distribution directories.
- `Sync` tasks producing deployment config sets.
- `Jar`, `Zip`, `Tar`, or Docker builds consuming rendered outputs.
- Packaging plugins adding test or environment-specific resources.
- Custom config-generation tasks writing files into `src/main/resources` or `build/resources`.

Example of a **security-broken configuration snippet**:

```kotlin
// DO NOT DO THIS: antipattern illustration.
tasks.named<org.gradle.language.jvm.tasks.ProcessResources>("processResources") {
    filesMatching("application.properties") {
        expand(
            mapOf(
                "databasePassword" to providers
                    .environmentVariable("DB_PASSWORD")
                    .get()
            )
        )
    }
}
```

Beyond config-cache risks from referencing project APIs improperly at execution time, the biggest problem is that **the password ends up in the processed output file**. If that file enters a JAR or CI artifact, the password can be extracted. You cannot "patch" it simply by suppressing console logs; the value remains inside the artifact.

**Better:** packaged resources hold only public/non-sensitive settings; secrets are supplied at runtime via an appropriate mechanism.

## 9. How Should Secrets Be Provided at Runtime?

Instead of substituting secrets into resources at build time:

```text
CI build (no production secrets)
   |
   +--> compile/test/package
   |
   v
shared JAR artifact
   |
   +--> staging deploy: inject staging secret at runtime
   |
   +--> production deploy: inject production secret at runtime
   |
   v
application reads needed secret at runtime
```

Benefits:

- No rebuild needed merely to rotate credentials.
- Artifacts are credential-free by design.
- A single tested artifact can be promoted across environments.
- Secret managers or deployment platforms manage rotation/access control.
- Fewer privileges required on runners performing compilation/packaging.

### 9.1. Java 17 Example Reading a Credential at Runtime Without Printing Its Value

This is a **separate standalone program** illustrating runtime input without using `app.properties`:

**File `RuntimeCredentialCheck.java`:**

```java
public final class RuntimeCredentialCheck {
    private RuntimeCredentialCheck() {
    }

    public static void main(String[] args) {
        String token = System.getenv("APP_API_TOKEN");

        if (token == null || token.isBlank()) {
            System.out.println("Runtime credential unavailable");
            return;
        }

        // Never write the token to stdout, files, metrics, or exception messages.
        System.out.println("Runtime credential available");
    }
}
```

Compile:

```bash
javac RuntimeCredentialCheck.java
java RuntimeCredentialCheck
```

Without `APP_API_TOKEN`, exact stdout:

```text
Runtime credential unavailable
```

If tested with a **dummy value carrying no real privileges**:

```bash
APP_API_TOKEN=demo-only java RuntimeCredentialCheck
```

Stdout:

```text
Runtime credential available
```

This example checks only presence of a value, **performs no real API authentication**, and does not guarantee every secret is safe merely because it is read at runtime. Environment variables can still leak via container configs, process inspection permissions, child processes, crash dumps, telemetry, or machine administrators. For critical systems, use a secret manager, workload identity, or platform-managed volumes/file descriptors instead of treating environment variables as impenetrable.

### 9.2. Do Not Turn Runtime Secrets into Packaging Task Inputs

Avoid:

```kotlin
// DO NOT DO THIS:
val token = providers.environmentVariable("APP_API_TOKEN")
tasks.named<org.gradle.language.jvm.tasks.ProcessResources>("processResources") {
    inputs.property("apiToken", token)
}
```

Declaring an unused input provides no functional value, while pulling a secret into Gradle's task model/fingerprints makes the design harder to audit. If a resource does not need the token, **do not read the token in build logic**.

If a build task genuinely needs a credential (such as publishing to a private repository), use the corresponding repository credentials API, CI permissions, and avoid printing or writing outputs. That is a controlled exception distinct from **generating application resources**.

## 10. Common Leak Paths

`println(password)` is far from the only way secrets leak. Audit **the entire data lifecycle**:

| Leak vector | Example | Prevention |
| --- | --- | --- |
| Resource output | `build/resources/main/application.properties` contains a token | Never pass secrets to `expand`/`filter` |
| JAR/ZIP/distribution | Resource file packaged into an artifact | Package only data approved to be public |
| Build logs | `println(System.getenv("DB_PASSWORD"))` | Never print raw values, even when debugging |
| Exceptions | `error("Bad token: " + token)` | Keep secrets out of error messages |
| Task inputs/diagnostics | Secret becomes a packaging task input | Avoid secret-dependent artifacts |
| Build cache | Output containing a secret is stored/reused | Keep outputs secret-free; review cache policy |
| Configuration cache | Build logic retains sensitive info in state | Do not read/hold secrets in configuration unnecessarily |
| Build scan / tracing | Automatic or custom capture of env/args | Verify data collection/redaction policies |
| CI artifacts | Uploading all of `build/` or logs with config files | Allowlist paths; scan and restrict download access |
| Command line | `-Ppassword=...`, `-Dtoken=...` in process args | Avoid raw secrets on command lines |
| Version control | Committing `application-prod.properties` with credentials | Never commit secrets; use CI secret stores |
| Docker image | `COPY build/ ...` or `ARG SECRET` baked into layers | Never bake secrets into image layers |
| Test output | Integration tests log full config | Use dummy values in tests; never print secrets |
| IDE sync | Plugins/init scripts/console expose config | Review plugins and credential storage |
| Temp disk files | Config file with secret left in runner workspace | Avoid creating or tightly scope lifetime/permissions |

**A build script that "never prints secrets" can still leak secrets if build products contain them.** Security starts with deciding where data is read and written, not just scrubbing log formatting.

## 11. Build Cache and UP-TO-DATE: Why Secret-Dependent Outputs Are Dangerous

Gradle uses task inputs, outputs, and metadata to decide whether to re-run tasks and whether outputs can be reused from the build cache. If an environment value is **injected into output**, by principle it affects output bytes.

For the **public** value `PUBLIC_LABEL` in our example:

```kotlin
inputs.property("publicLabel", publicLabel)
```

this makes sense: changing the label lets Gradle track the change and regenerate the resource. However, distinguish:

- **`UP-TO-DATE`:** task inputs/outputs match local state, skipping re-execution.
- **`FROM-CACHE`:** outputs are restored from the build cache when eligible and a cache hit occurs.
- **`NO-SOURCE`/`SKIPPED`:** task skipped for another reason; does not guarantee the resource was generated properly.
- **`--rerun-tasks`:** forces tasks to re-run; **does not erase secrets already written into outputs**.
- **`clean`:** removes local project build outputs; **does not delete previously uploaded artifacts or remote cache entries**.

If a secret enters an output file and that output gets cached or uploaded, deleting the workspace file cannot recall every copy. Disabling the build cache for a specific task may reduce one propagation path **without solving the fact that the secret is still in the output/JAR**. The real fix is **never producing artifacts containing secrets**.

### 11.1. Do Not Rely on Cache Configuration as Your Sole Security Barrier

Configuration like:

```kotlin
tasks.named("processResources") {
    outputs.cacheIf { false }
}
```

affects task cacheability, yet **does not** make a secret-bearing resource safe. Output can still be consumed by `jar` and published; CI can still archive `build/`. Never treat `cacheIf { false }` as a substitute for secret management.

### 11.2. What If Different Environments Share a Remote Cache?

When a task legitimately produces different outputs based on **public** variables, ensure every output-affecting input is tracked by Gradle. Omitting an input can cause a task to reuse outputs meant for another environment.

For secrets, however, "registering the secret as an input so caching keys stay accurate" remains a risky design. For artifacts deployed across multiple environments, remove secrets from the build step instead of trying to cache a secret-bearing file cleanly.

## 12. Configuration Cache and `Provider`: Performance Does Not Mean Security

The Configuration Cache helps Gradle avoid reconfiguring the entire build when build logic is compatible. `providers.environmentVariable` fits well in the Provider model and is designed to work with Gradle configuration tracking.

Nevertheless:

1. **Configuration cache compatibility does not encrypt data automatically.**
2. If you materialize a secret during configuration phase, the value can enter state/logic observed by plugins or tools.
3. Passing secrets into closures/task actions or the project model creates both security risks and configuration-cache compatibility issues.
4. Reading the environment too broadly makes it hard to identify which inputs are truly needed.
5. External plugins can still log/capture data; check plugin provenance and data-collection policies.

**Principle:** use `Provider` for **valid, minimal build inputs**; never treat the existence of `Provider` as an excuse to feed sensitive information into Gradle.

In the `PUBLIC_LABEL` example, the task declares the `Provider` as an input and reads the public value only during file filtering. Execution-time actions should avoid arbitrary references to the `Project` object or APIs restricted by the configuration cache.

## 13. Build Once, Deploy Many vs. Per-Environment Filtering

Two strategies exist:

| Strategy | How it works | Pros | Risks / considerations |
| --- | --- | --- | --- |
| Build-time public filtering | Gradle produces different resources per environment | Convenient for UI labels, docs, static metadata | Requires rebuilding per environment; easy to mix up artifacts |
| Runtime config injection | Build creates one shared artifact; environment supplies config at startup | Easy testing/reproducibility and credential isolation | Requires runtime config / secret manager mechanism |

Good fit for build-time filtering: writing `app.title=Staging Demo` into a test-purpose artifact, provided the label is truly public and the artifact is clearly identified.

Good fit for runtime injection: production DB passwords, API tokens, tenant-specific keys, credentialed endpoints, or certificate private keys. Never generate `application-prod.properties` containing secrets and package it into a release JAR.

Some systems require an **external runtime configuration file** outside the JAR, e.g., mounted at `/etc/app/config.properties` or a container config folder. That file must carry tight permissions, never be committed, and never be accidentally uploaded as a build artifact. Moving secrets into runtime files still requires filesystem permission management and secret lifecycle controls; it is not automatically safer than environment variables under every threat model.

## 14. Inspecting Artifacts Before Release

For the Section 6 example project, useful checks include:

### 14.1. Inspecting Source/Template and Output

```bash
./gradlew --quiet clean processResources
cat src/main/resources/app.properties.template
cat build/resources/main/app.properties
```

In PowerShell:

```powershell
.\gradlew.bat --quiet clean processResources
Get-Content src\main\resources\app.properties.template
Get-Content build\resources\main\app.properties
```

Both files may contain only public values. In real projects, automate output scanning/review rather than relying solely on visual inspection.

### 14.2. Listing Files Inside the JAR

```bash
./gradlew --quiet jar
jar tf build/libs/safe-resources-lab.jar
```

Verify `app.properties` is present as expected, with no `.env`, `credentials.json`, `private.key`, secret directories, or unexpected files.

**Listing filenames alone is not enough** to prove contents are secret-free: a file named `app.properties` can still hold a password. Scan rendered resource contents and artifacts per security policy, making sure the scanner never prints raw secrets to logs.

### 14.3. Files That Should Never Enter `src/main/resources`

Examples:

```text
src/main/resources/.env
src/main/resources/application-prod-with-password.properties
src/main/resources/credentials.json
src/main/resources/private.key
src/main/resources/service-account-key.json
```

Do not store secret files in the resource tree hoping `processResources` will skip them. The Java plugin copies resources present in the source directory by default. You can add `exclude` as defense-in-depth, yet the right fix is **never putting secrets in the source tree** and using an allowlist for packaged files when needed.

### 14.4. Extra Defense with `exclude`

Illustrative Kotlin DSL snippet:

```kotlin
tasks.named<org.gradle.language.jvm.tasks.ProcessResources>("processResources") {
    exclude("**/.env", "**/secrets/**", "**/*.p12", "**/*.key")
}
```

This reduces the risk of copying files matching those patterns. It **does not detect secrets inside innocuously named files** and does not protect other tasks that copy sources directly. Never rely on `exclude` alone instead of source hygiene, security reviews, and artifact scanning.

## 15. File Formats and Escaping: Real-World Traps

### 15.1. `.properties` Is Not JSON or YAML

In Java `.properties`, `=`, `:`, backslashes, newlines, and Unicode have specific parsing rules. `Properties.load(InputStream)` follows traditional format behavior; never blindly concatenate arbitrary strings into the file.

In the example with an ASCII label, the allowlist suffices for the lesson's goal. If Vietnamese Unicode or arbitrary characters are needed, pick proper encoding/escaping and test both the **write** step and the Java **read** step rather than simply widening a regex to permit everything.

### 15.2. Placeholders Use Template Syntax

In the resource template:

```properties
app.title=${label}
```

`expand` interprets placeholders via the Groovy template engine. If source files already use `$` for another tool, template collisions can happen. Filter only target files and choose clear placeholder names.

Resource files like JSON, CSS, shell scripts, or YAML contain special characters. Never run `expand` across all files with `**/*`; doing so can corrupt syntax and widen leak surface.

### 15.3. Never Trust Environment Variables as Clean Data

Even public variables can come from CI jobs, terminals, or orchestration systems. You should:

- Restrict the list of variables read.
- Validate values against the target format.
- Limit length.
- Never include raw values in errors or logs if potentially sensitive.
- Pick explicit fallbacks when missing.
- Never auto-render unreviewed environment variables.

A multi-line string containing a newline can turn a single `app.title=...` line into multiple new keys inside `.properties`. The small allowlist in the main example prevents both accidental breakage and unintended property injection.

## 16. CI/CD: Separating Build Permissions from Deploy Permissions

A sound pipeline typically looks like:

```text
Checkout
  |
  v
Compile + unit test
  |
  v
Artifact scan / packaging QA
  |
  v
Publish immutable artifact
  |
  +--> Staging deploy (inject runtime config + staging secret)
  |
  +--> Production deploy (inject runtime config + production secret)
```

Recommended controls:

1. **Build runners** must not receive production secrets unless truly required and strictly isolated.
2. **Deploy jobs** access only environment-specific secrets with least privilege.
3. Single-build artifacts should have digests/checksums verifying staging and production run identical bytes.
4. Logs and build scans must obey redaction policies; never add `println(env)` for debugging.
5. Artifact retention and download permissions must be controlled; sensitive resources inside an artifact can persist long in storage.
6. Secret rotation should not force rebuilding the JAR when secrets are supplied at runtime.
7. Generated files in CI workspaces must follow cleanup policies, though cleanup **cannot recall already-uploaded artifacts**.
8. Pipeline scanners should fail builds upon detecting secrets while avoiding printing raw secrets to console reports.

If a build needs credentials to **download dependencies from a private repository**, that is a separate use case: credentials are for Gradle network access, not application runtime config. Keep credentials scoped to repository authentication, never passing them into `expand` on app resources.

## 17. Secrets in Gradle Properties and Environment: Picking the Right Purpose

Gradle has multiple configuration sources:

- Environment variables (`providers.environmentVariable`).
- Gradle properties (`providers.gradleProperty`).
- System properties (`providers.systemProperty`).
- CI/IDE-specific settings, init scripts, credential helpers, and secret managers.

**No source automatically makes a value "safe to embed into a JAR".** Differences lie primarily in delivery mechanism and access scope.

For credentials used to **publish** artifacts or read private Maven repos, use task/repository credential APIs and secret management, not resource processing tasks. For application API tokens, supply them at runtime. For public labels, use `Provider` and controlled `processResources` if build-time embedding is genuinely acceptable.

### 17.1. `-Ppassword=...` Can Leak via the Command Line

A command like:

```bash
# DO NOT DO THIS with real secrets.
./gradlew assemble -PdbPassword=real-production-password
```

can expose data through process argument listings, shell history, CI logs, or monitoring tools. Use secret stores and proper API credentials instead. Never use the example's placeholder string as an actual password; it illustrates an antipattern.

### 17.2. `gradle.properties` Is Not Automatically a Safe Secret Vault

A `gradle.properties` inside a repository may be committed or read by anyone with source access. A user-home file has a different scope yet still requires file permission controls and machine hygiene. Never commit real tokens just because Gradle has a property-reading API.

### 17.3. Runtime Environment Is Not Perfect for Every Case

Storing secrets in the runtime environment suits some platforms, yet carries risks if:

- The process is compromised.
- Users have permissions to inspect process/container environments.
- The application or a dependency logs its entire config.
- Secrets inherit into unnecessary child processes.
- Monitoring systems collect environment variables without proper policy.

For high security requirements, use service identities, secret managers, or workload identities, keeping secret lifetimes as short as needed.

## 18. Debugging When Resource Filtering Behaves Unexpectedly

### 18.1. `processResources` Reports `UP-TO-DATE` Yet File Did Not Change

Check:

- Was `PUBLIC_LABEL` supplied to that exact Gradle invocation?
- Did the `Provider` receive the expected value? Never print secrets; check only public variables.
- Does the task have `inputs.property("publicLabel", publicLabel)`?
- Is `app.properties.template` inside `src/main/resources`?
- Does `filesMatching` match the exact relative path?
- Are you reading `build/resources/main/app.properties` rather than an old file elsewhere?
- Did another plugin overwrite/recopy the resource afterward?

Run:

```bash
./gradlew processResources --info --console=plain
```

If stale output is suspected, you can run:

```bash
./gradlew clean processResources --console=plain
```

This cleans project build outputs; it does not revoke any previously published artifacts or caches containing secrets if a leak occurred earlier.

### 18.2. "Template variable not found" Errors

If the template has `${label}` while the mapping uses key `title`, `expand` fails because `label` is undefined. Align keys:

```kotlin
filesMatching("app.properties.template") {
    expand(mapOf("label" to publicLabel.get()))
}
```

This is a **configuration snippet** placed inside `ProcessResources`; it is not a standalone runnable script without `publicLabel` and the plugin.

Never fix this by passing all of `System.getenv()` just to populate every placeholder. That can pull secrets into the template context.

### 18.3. Resource Missing at Runtime

If Java code:

```java
Main.class.getResourceAsStream("/app.properties")
```

returns `null`, verify:

1. Does `src/main/resources/app.properties.template` exist?
2. Did `processResources` generate the file and rename it to `app.properties`?
3. Does `build/resources/main/app.properties` exist?
4. Is the file at the root of the JAR?
5. Is the application running with the right classpath?

The leading `/` in `getResourceAsStream("/app.properties")` means search at the classpath root, not the filesystem root.

### 18.4. Build Differs Between Local and CI

Common causes:

- CI does not set `PUBLIC_LABEL`, so fallback is used.
- Local sets different shell variables, producing a different JAR.
- Task omits declaring the input, so cached/up-to-date outputs fail to refresh when variables change.
- CI uses a different JDK/Gradle Wrapper.
- Resource templates or environment formatting differ.
- Another packaging task pulls in an unrendered resource.
- Repository accidentally committed and copied a sensitive `.env` file.

An environment difference **is not automatically a bug** if per-environment builds are intentional. However, establish clear artifact identification policies and never mix staging and production JARs. For a single shared artifact, move varying configs to runtime.

## 19. Troubleshooting Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `app.title=${label}` remains unchanged after build | `filesMatching` did not match, action didn't run, or resource wasn't filtered | Check input path, output, and task configuration |
| `MissingPropertyException` during `expand` | Template key missing from map | Declare explicit mapping; do not dump entire env |
| Output resource contains literal `null` or is blank | Provider empty, missing fallback, or insufficient validation | Use valid `orElse` and validate public values |
| Newline in value breaks `.properties` | Unescaped/unvalidated for target format | Use allowlist or appropriate serializer |
| Resource from old build appears in JAR | Task outputs/cache/inputs mismatched | Check `inputs`, clean in test environment, inspect JAR |
| `processResources` runs yet Java misses resource | File not renamed/copied to right classpath location | Inspect `build/resources/main` and `jar tf` |
| Gradle says JDK 17 not found | Toolchain missing or resolver unconfigured | Install/configure JDK or proper toolchain resolver |
| Token leaked in JAR | Secret filtered into resource | Revoke artifact, rotate token, fix pipeline, assess impact |
| Token leaked in CI log | Printed raw secret, exception, or plugin log | Purge logs if possible, rotate, and redact |
| Build cache contains secret | Task output or input holds secret | Control cache access/retention, rotate, remove secret from outputs |
| Excluded `.env` yet still leaked | Secret sits in differently named file or copied by another task | Source hygiene, artifact scanning, review packaging tasks |
| Kotlin DSL fails to resolve `ProcessResources` | Missing plugin/context or unimported type | Use fully qualified type name and Java/Application plugin |
| Gradle config-cache reports project access at execution | Action uses project APIs at wrong time | Prepare `Provider`/task inputs properly; avoid capturing `Project` |
| Runtime secret missing | Deploy did not inject runtime config/identity | Check orchestration/secret manager; do not bake secrets into JAR |

### 19.1. If a Secret Has Actually Leaked

Do not merely edit source code and consider it done. Execute a proper incident response:

1. **Revoke/rotate the exposed credential** with appropriate urgency.
2. Identify every exposure location: Git history, JAR, ZIP, Docker layers, CI artifacts, build logs, build caches, build scans, backups.
3. Revoke/restrict access to retained copies; never claim all copies are deleted without proof.
4. Assess access impact, audit events, and incident scope per policy.
5. Fix the pipeline so builds no longer read or package secrets.
6. Add secret scanning and release artifact checks to prevent recurrence.
7. Verify a fresh release build from scratch on a clean runner before use.

**Never print the real token into incident reports** to prove it leaked. Report the secret type, affected locations, and timestamps with redacted evidence.

## 20. Practice Exercises

**Exercise A — Classifying data.** Given `PUBLIC_LABEL`, `DB_PASSWORD`, `PUBLIC_DOCS_URL`, `APP_API_TOKEN`, and `PRIVATE_KEY`, determine which may appear in artifacts once confirmed public and which must be supplied at runtime.

**Exercise B — Building resources from a public variable.** Create the Section 6 project, run with defaults, and confirm stdout `Gradle resources`. Then set `PUBLIC_LABEL="Staging Demo"`, re-run, and confirm output resource updates to `app.title=Staging Demo`.

**Exercise C — Changing inputs.** Run `processResources` twice with the same `PUBLIC_LABEL` and observe task states; change the value and re-run. Why is `inputs.property("publicLabel", publicLabel)` critical?

**Exercise D — Allowlist.** Try `PUBLIC_LABEL='line1=line2'` in the example project. Why should the build fail instead of inserting an invalid string into `.properties`? Why do we avoid printing the raw input in the exception?

**Exercise E — Inspecting the JAR.** Run `jar tf build/libs/safe-resources-lab.jar`. Locate `app.properties`, show that packaged resources are readable, and explain why this mechanism must never be used for `APP_API_TOKEN`.

**Exercise F — Runtime credential.** Compile `RuntimeCredentialCheck.java`, run without the variable and with a dummy value. Why does the program print only available/unavailable status rather than the actual token?

**Exercise G — Separating environments.** Propose a pipeline building one shared JAR for staging and production, supplying secrets only at deploy time. Describe how to verify both environments run the exact same artifact hash.

**Exercise H — Antipattern.** A teammate writes `expand(mapOf("password" to System.getenv("DB_PASSWORD")))` inside `processResources`. Explain at least four places the password can persist and how to redesign it.

**Exercise I — Encoding data.** If a project needs Vietnamese accented labels or URLs with special characters in `.properties`, why is the ASCII allowlist insufficient? Choose a proper escaping/serialization approach and test with real `Properties.load`.

**Exercise J — CI verification.** Design a pre-publish checklist covering: no `.env`/keys in archives, no credentials in generated resources, no secrets in logs, proper artifact retention, and restricting production secrets exclusively to runtime deploy jobs.

### Self-Check Questions

1. What is `processResources` in the Java plugin?
2. Where do resources from `src/main/resources` typically go before entering a JAR?
3. How does `filesMatching(...)` reduce risk and scope filtering?
4. Does `expand(...)` do only plain string replacement or use a template engine?
5. Why should you never render all of `System.getenv()`?
6. How does `providers.environmentVariable` differ from reading env directly in build code?
7. How does `inputs.property` help Gradle determine task state?
8. Why is recording a secret as a task input not a security measure?
9. Since a JAR is a ZIP archive, can anyone receiving it read `app.properties`?
10. Why is a `PUBLIC_` prefix not sufficient proof of safety?
11. Why does a `.properties` file require format-specific escaping/validation?
12. Does `--quiet` automatically hide secrets if an app prints a token?
13. Does `--offline` protect secrets in build outputs?
14. Why does `outputs.cacheIf { false }` fail to stop leaks into a JAR?
15. When should you use runtime environment or a secret manager?
16. How does "build once, deploy many" keep production secrets out of builds?
17. Through which paths can runtime environment variables leak?
18. How do you distinguish `UP-TO-DATE` from `FROM-CACHE`?
19. If Java `getResourceAsStream` returns null, which files/paths should you check?
20. If a credential already entered a published artifact, why is deleting the workspace file not enough?
21. Why can an artifact that varies per staging/production make reproducibility harder?
22. What should you check after modifying resource filtering when IDE/CI report different results?

**Official references:** [Gradle — Copying files](https://docs.gradle.org/current/userguide/working_with_files.html); [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html); [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html); [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html); [Java — Properties API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Properties.html).

**Takeaway:** Filtering resources **writes values into output files**; if a value is a secret, it can end up in `build/resources`, JARs, distributions, CI artifacts, caches, or logs. Use `processResources`/`expand` exclusively for **verified public data** with allowlists and explicit task inputs; supply credentials at runtime via managed mechanisms and scan artifacts before release.