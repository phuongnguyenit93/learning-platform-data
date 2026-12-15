# Replacing Implementation-Dependent Configuration with Supported Contracts (Java 11+)

## 1. Orientation: verify the API, not merely that the program runs

In Java, an application can compile and run on one JVM version, yet break after a JDK update, vendor switch, OS change, or library upgrade. A common source of risk is **depending on implementation details** — internal classes, private fields, runtime paths, provider names, unguaranteed JVM flags, or implementation class names loaded from config.

The topic "**Replacing implementation-dependent configuration with supported contracts**" requires an architectural shift: express the **required behavior** in your application's configuration and code, then implement that behavior via **documented public APIs/SPIs**, rather than hardcoding an internal mechanism true for only one JDK.

Examples:
- Need Base64 encoding → `java.util.Base64`, not legacy `sun.misc` classes.
- Need HTTP connections with a specific timeout → `java.net.http.HttpClient`, not instantiating an internal client class.
- Need SHA-256 → `MessageDigest.getInstance("SHA-256")`, without pinning provider `"SUN"` unless specifically required.
- Need a charset for data → `StandardCharsets.UTF_8`, without guessing the platform default.
- Need a custom provider/strategy → public interface + `ServiceLoader`, not reflection into private classes.
- Need to verify Java 11 compatibility → `javac --release 11`, `jdeps --jdk-internals`, `jdeprscan`, and tests.

These principles still apply on modern JDKs. This lesson does not recommend internal/legacy APIs as long-term solutions.

### Objectives

After this lesson, you will be able to:
1. Classify a dependency as a standard Java SE API, documented JDK API, supported SPI, vendor contract, or implementation detail.
2. Identify the "business intent" behind an internal option or class name.
3. Design a configuration schema with clear names/units/defaults/bounds and documented errors.
4. Rewrite code around public factories/interfaces rather than class names or private fields.
5. Test positive/negative cases and multi-JDK/operational compatibility.
6. Understand the limits of module-opening commands (`--add-opens`/`--add-exports`) and `jdeps`.
7. Run two Java 11 programs: public-contract configuration and ServiceLoader SPI.

## 2. What is a supported contract?

A **contract** is an agreement on names, types, behavior, errors, bounds, data formats, and supported versions published by the owner of an API/config. "Supported" does not mean the implementation never changes; it means users can rely on the **promised behavior** within the specified version/vendor scope.

| Type | Java 11 example | Nature of commitment |
| --- | --- | --- |
| Java SE standard API | `java.nio.file.Files`, `java.util.Base64`, `java.time.Duration` | Standardized contract in Java SE and Javadoc |
| Public JDK API | `java.net.http.HttpClient`, `jdk.jfr` | Public documentation states functionality; verify runtime/module support |
| Standard SPI | `ServiceLoader`, Java Security provider framework | Published interface and provider discovery rules |
| Library API | Public API of a maintained library | Contract per library docs/version and support policy |
| Application config | `http.connectTimeoutMillis=1500` | Application team owns schema, validation, defaults, and migration |
| Vendor-specific documented option | Certain performance JVM flags/settings | May be supported in stated runtime/version; not portable by default |
| Private/internal implementation | `jdk.internal.*`, private JDK fields | Not an application-facing compatibility contract |

**Do not judge solely by package prefix.** Some `com.sun.*` packages are documented JDK-specific APIs; some `public` classes are still internal or unexported across module boundaries. Read API docs/module metadata and verify scope. Conversely, reflection code succeeding today does not guarantee private fields will still exist tomorrow.

### 2.1. Commitment to behavior, not concrete classes

`HttpClient.newBuilder().build()` returns an `HttpClient` with published APIs and behavior. Which concrete class a JDK chooses to instantiate is not something client code needs to know. Tests should verify timeout, redirect policy, or actual responses rather than writing:

```java
// ANTI-PATTERN - illustrative code, implementation-dependent:
boolean correct = client.getClass().getName()
        .equals("jdk.internal.net.http.HttpClientImpl");
```

An update can rename the class while preserving the contract, causing tests like this to fail unnecessarily.

### 2.2. Public APIs also have limits

Using public APIs does not eliminate input or environmental errors: `IOException`, `NoSuchAlgorithmException`, `IllegalArgumentException`, `ServiceConfigurationError`, provider/filesystem differences, or network issues. Proper design must adhere to **preconditions, error behavior, and documentation**. "Implementation-independent" does not mean "no testing needed".

## 3. Signs of fragile configuration

| Sign | What does it depend on? | How to verify |
| --- | --- | --- |
| `impl.class=jdk.internal....` | Private JDK class name | Identify the public factory/interface actually needed |
| `Class.forName("sun....")` | Runtime implementation package | Find documented API/SPI |
| `Field.setAccessible(true)` into Java core | Internal layout, module openness | Use targeted public getters/methods |
| `--add-opens` with unclear reason | Deep reflection into internals | Audit dependency, owner, and migration path |
| `--add-exports` | Accessing normally unexported package | Replace with public API; treat flag as workaround |
| `digest.provider=SUN` | Specific provider | Use JCA algorithm selection if policy allows |
| Undocumented `sun.*`/`jdk.*` system property | Hidden implementation switch | Check support on target JDK/vendor; avoid as app contract |
| `http.clientImpl=...` | Network engine class | `HttpClient` builder + public options |
| Tests comparing `getClass().getName()` | Concrete factory result | Test output and semantics |
| Hardcoded paths into `java.home` or runtime JARs | JDK distribution layout | Use public resource/process/file APIs |
| Miscellaneous `-XX` flags copied from old forums | Vendor/release-dependent tuning | Read JVM docs, benchmark, and keep rollback |

**Not every `-XX` flag is wrong.** Some are documented runtime options. The mistake is turning those flags/paths into a portable requirement across all JVMs without a support matrix.

### 3.1. Hidden dependencies beyond imports

Do not just grep for `import sun.*`. Check:
- Dynamic reflection, `MethodHandles.privateLookupIn`, private member access.
- Class names stored in properties/YAML/JSON/env vars.
- Precompiled dependencies, shaded/multi-release JARs.
- Build scripts/launcher configs, Java agents, JNI/native code.
- `META-INF/services` and resource packaging.
- Vendor-specific security providers/keystores.
- Tests asserting internal implementation details.
- Default encoding/locale/timezone/OS path configs.

`jdeps` output does not replace searching for class names constructed dynamically via strings or configuration.

## 4. Transformation model: intent → contract → hidden implementation

```text
Legacy config (fragile)
  internal.class = jdk.internal...
  digest.provider = SUN
  timeout = 1500
  reflect.privateField = ...

              |
       Identify intent
              |
              v

New application config (semantically stable)
  digest.algorithm = SHA-256
  storage.charset = UTF-8
  http.connectTimeoutMillis = 1500
  http.redirects = NEVER

              |
       Typed parsing/validation
              |
              v

Public API/SPI
  MessageDigest.getInstance(algorithm)
  Files.* / StandardCharsets.UTF_8
  HttpClient.newBuilder()
  ServiceLoader<Formatter>
```

The contract must satisfy:
- **Config names express behavior**, not field/class locations.
- **Clear units and scope**: connect timeout differs from request timeout; ms differs from s.
- **Valid values** are bounded, with published defaults.
- **Error policy**: reject, fallback, or warn depending on risk.
- **Versioning**: document old → new key migration.
- **Security**: never log credentials; never allow arbitrary class loading from untrusted input.
- **Observability**: verify effective settings via APIs, not by printing private implementation classes.

### 4.1. Timeout example

`http.timeout=1500` is ambiguous. In Java 11 `HttpClient`:
- `connectTimeout(Duration)`: timeout for establishing the connection.
- `HttpRequest.Builder.timeout(Duration)`: timeout for a single request.

Do not assume a 1.5-second connect timeout acts as an overall deadline across all attempts/retries in a service. If the business requirement is a total deadline, define a separate contract with its own budget and cancellation/retry handling.

### 4.2. Config allowlist

A schema might accept exactly four keys:

```properties
storage.charset=UTF-8
digest.algorithm=SHA-256
http.connectTimeoutMillis=1500
http.redirects=NEVER
```

If `jdk.internal.http.impl=SomeImpl` is also read from input, the program can **reject** it as an out-of-contract key. This is a hypothetical key created by the lesson, **not a claim that the JVM has such a real system property**.

For systems requiring multiple config versions, include a schema version and deprecation window; never silently drop old keys and change behavior without notice.

## 5. Preferred API replacements

### 5.1. Base64

`sun.misc.BASE64Encoder` is a classic example of an internal dependency to avoid. Public API:

```java
String encoded = Base64.getUrlEncoder().withoutPadding()
        .encodeToString("Java 11".getBytes(StandardCharsets.UTF_8));
String decoded = new String(
        Base64.getUrlDecoder().decode(encoded),
        StandardCharsets.UTF_8);
```

The snippet above is a **code fragment** inside a method and needs imports. `Base64` provides Basic, URL-safe, and MIME encoders. Pick the exact **wire format**: replacing an older encoder with unpadded URL-safe Base64 can alter persisted data, so add golden tests for backward compatibility.

### 5.2. Files and charset

```java
String text = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, text, StandardCharsets.UTF_8);
```

This is a code fragment with `Path path` and proper `IOException` handling. `Files.readString/writeString` exist since Java 11. No need to call internal filesystem classes or guess OS encoding.

**Do not claim all no-charset APIs depend on the platform.** For example, `Files.newBufferedReader(Path)` in Java 11 uses UTF-8 per contract. What matters is verifying encoding per **specific API**, rather than inferring from implementations or defaults everywhere.

If legacy data was encoded with a different charset, build an explicit read/write migration; simply switching to UTF-8 can misdecode legacy data.

### 5.3. JCA and MessageDigest

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
byte[] result = digest.digest(
        "hello".getBytes(StandardCharsets.UTF_8));
```

`MessageDigest.getInstance("SHA-256")` uses Java's published security provider discovery mechanism. Do not force `"SUN"` unless required by compliance/hardware. SHA-256 is a standard algorithm by contract; digest bytes do not change across concrete provider classes.

In FIPS/HSM environments a specific provider may be required. In that case, use the **public JCA API with an approved provider**, document version/registration/policy, and fail closed when unavailable. "Portability" is never a reason to bypass security requirements.

**Plain SHA-256 is not a password storage solution.** The demo only verifies digest bytes of a test string.

### 5.4. HttpClient public builder

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(1500))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

This is a code fragment needing imports. It does not depend on concrete HTTP classes, internal connection pools, or private flags. HTTP/2 configuration is a **version preference**; if actually sending requests, inspect `HttpResponse.version()` to see which version was negotiated rather than relying on implementation names.

### 5.5. String internals

Depending on the private `String.value` field or internal JDK byte layout is not a contract. To obtain encoded bytes, use `String.getBytes(StandardCharsets.UTF_8)`. For UTF-16 units, use `charAt` or `toCharArray()`; for code points, use `codePoints()`.

`String.length()` returns the count of **UTF-16 code units**, not Unicode code points. Replacing internals with public APIs still requires understanding Unicode semantics properly.

## 6. SPI and ServiceLoader: extending via interfaces

When implementations must be swappable, a public **service interface** and `ServiceLoader` are usually the right tools:
- Consumers import only the service API.
- Provider classes implement the interface and are registered via resources or JPMS module declarations.
- Do not use `Class.forName` to guess private JDK class names in business code.
- Provider discovery/instantiation follows the `ServiceLoader` contract.
- When multiple providers exist, define a **selection policy** instead of blindly trusting iteration order.

### 6.1. Multi-file runnable example on Java 11

Create:

```text
src/lesson/api/Formatter.java
src/lesson/api/ServiceConsumer.java
src/lesson/impl/UpperFormatter.java
out/META-INF/services/lesson.api.Formatter
```

**`src/lesson/api/Formatter.java`**

```java
package lesson.api;
public interface Formatter {
    String render(String value);
}
```

**`src/lesson/impl/UpperFormatter.java`**

```java
package lesson.impl;
import java.util.Locale;
import lesson.api.Formatter;
public final class UpperFormatter implements Formatter {
    public UpperFormatter() {}
    public String render(String value) {
        return value.toUpperCase(Locale.ROOT);
    }
}
```

**`src/lesson/api/ServiceConsumer.java`**

```java
package lesson.api;
import java.util.ServiceLoader;
public final class ServiceConsumer {
    public static void main(String[] args) {
        Formatter formatter = ServiceLoader.load(Formatter.class)
                .findFirst().orElseThrow(
                        () -> new IllegalStateException("No formatter provider"));
        System.out.println("spiResult=" + formatter.render("portable"));
        System.out.println("usesPublicInterface=true");
    }
}
```

**Contents of `out/META-INF/services/lesson.api.Formatter`** (one line):

```text
lesson.impl.UpperFormatter
```

Illustrative **Unix/macOS shell** commands to write metadata and compile:

```bash
mkdir -p out/META-INF/services
printf 'lesson.impl.UpperFormatter\n' > out/META-INF/services/lesson.api.Formatter
javac -encoding UTF-8 --release 11 -d out \
  src/lesson/api/Formatter.java \
  src/lesson/api/ServiceConsumer.java \
  src/lesson/impl/UpperFormatter.java
java -cp out lesson.api.ServiceConsumer
```

On Windows, use equivalent file creation commands and pass the appropriate paths to `javac`; do not copy `mkdir -p` or `printf` verbatim in PowerShell.

**Verified stdout on JDK 24 with `--release 11`:**

```text
spiResult=PORTABLE
usesPublicInterface=true
```

`ServiceLoader.findFirst()` exists in Java 11. In production, when multiple providers exist, `findFirst` is not a sufficiently safe business selection policy. Publish an id/capability and handle conflicts, provider errors, and trust boundaries.

**Important note:** placing `lesson.impl.UpperFormatter` inside `META-INF/services` does not violate the principle: that is registration metadata **per the SPI contract**, supplied by the provider owner. What must be avoided is business code guessing **private JDK/framework implementation names** without a contract.

### 6.2. Named modules use `uses`/`provides`

In JPMS, the service consumer module declares `uses lesson.api.Formatter;`; the provider module declares `provides lesson.api.Formatter with lesson.impl.UpperFormatter;` along with `requires` on the API module. The API package must be properly `exports`-ed.

This is a **`module-info` principle**, not a standalone file in the classpath example. Do not mix classpath resource mechanisms with named-module packaging without verifying the build.

### 6.3. Failure modes of SPI

`ServiceConfigurationError` can happen when a provider class fails to load, the resource format is invalid, dependencies are missing, or the provider is invalid. If the service is mandatory, fail fast with a clear error. If optional, define a documented fallback. Never mask provider errors by catching all `Throwable` and continuing silently.

## 7. Primary Java 11 program: contract-based configuration

`SupportedContractDemo.java` demonstrates:
- Loading UTF-8 properties via `Files.newBufferedReader(path, UTF_8)` and `Properties.load(Reader)`.
- Accepting only four keys with public semantics.
- Rejecting a simulated internal key and invalid timeout.
- Mapping timeout and redirect policy to the `HttpClient` public builder.
- Using `MessageDigest` with algorithm SHA-256 instead of a provider name.
- Round-tripping URL-safe Base64 with UTF-8.
- Making no Internet requests and deleting the **temporary** config file after testing.

### 7.1. Source code `SupportedContractDemo.java`

```java
import java.io.IOException;
import java.io.Reader;
import java.net.http.HttpClient;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Base64;
import java.util.Properties;
import java.util.Set;

public final class SupportedContractDemo {
    private static final Set<String> ALLOWED = Set.of(
            "storage.charset", "digest.algorithm",
            "http.connectTimeoutMillis", "http.redirects");

    private static final class Settings {
        final Charset charset;
        final String digestAlgorithm;
        final int connectTimeoutMillis;
        final HttpClient.Redirect redirects;

        Settings(Charset charset, String digestAlgorithm,
                 int connectTimeoutMillis, HttpClient.Redirect redirects) {
            this.charset = charset;
            this.digestAlgorithm = digestAlgorithm;
            this.connectTimeoutMillis = connectTimeoutMillis;
            this.redirects = redirects;
        }

        static Settings from(Properties properties) {
            if (!ALLOWED.containsAll(properties.stringPropertyNames())) {
                throw new IllegalArgumentException("Unknown config key");
            }
            if (!"UTF-8".equals(properties.getProperty("storage.charset"))) {
                throw new IllegalArgumentException("Unsupported charset policy");
            }
            if (!"SHA-256".equals(properties.getProperty("digest.algorithm"))) {
                throw new IllegalArgumentException("Unsupported digest policy");
            }
            String rawTimeout =
                    properties.getProperty("http.connectTimeoutMillis");
            int timeout;
            try {
                timeout = Integer.parseInt(rawTimeout);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException("Invalid timeout", e);
            }
            if (timeout < 1 || timeout > 60000) {
                throw new IllegalArgumentException("Timeout out of policy");
            }
            if (!"NEVER".equals(properties.getProperty("http.redirects"))) {
                throw new IllegalArgumentException("Unsupported redirect policy");
            }
            return new Settings(StandardCharsets.UTF_8, "SHA-256",
                    timeout, HttpClient.Redirect.NEVER);
        }
    }

    private static String hex(byte[] data) {
        StringBuilder result = new StringBuilder(data.length * 2);
        for (byte b : data) {
            int value = b & 0xff;
            result.append(Character.forDigit(value >>> 4, 16));
            result.append(Character.forDigit(value & 0x0f, 16));
        }
        return result.toString();
    }

    public static void main(String[] args) throws Exception {
        Path temporaryConfig =
                Files.createTempFile("supported-contract-", ".properties");
        try {
            String text = "storage.charset=UTF-8\n"
                    + "digest.algorithm=SHA-256\n"
                    + "http.connectTimeoutMillis=1500\n"
                    + "http.redirects=NEVER\n";
            Files.writeString(temporaryConfig, text, StandardCharsets.UTF_8);

            Properties properties = new Properties();
            try (Reader reader = Files.newBufferedReader(
                    temporaryConfig, StandardCharsets.UTF_8)) {
                properties.load(reader);
            }
            Settings settings = Settings.from(properties);

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofMillis(
                            settings.connectTimeoutMillis))
                    .followRedirects(settings.redirects)
                    .build();

            MessageDigest digest =
                    MessageDigest.getInstance(settings.digestAlgorithm);
            String sha256 =
                    hex(digest.digest("hello".getBytes(settings.charset)));

            String sample = "Java 11 - UTF8";
            String encoded = Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(sample.getBytes(settings.charset));
            String decoded = new String(
                    Base64.getUrlDecoder().decode(encoded), settings.charset);

            Properties unknown = new Properties();
            unknown.putAll(properties);
            unknown.setProperty("jdk.internal.http.impl", "SomeImpl");
            boolean unknownImplKeyRejected = false;
            try {
                Settings.from(unknown);
            } catch (IllegalArgumentException expected) {
                unknownImplKeyRejected = true;
            }

            Properties invalid = new Properties();
            invalid.putAll(properties);
            invalid.setProperty("http.connectTimeoutMillis", "0");
            boolean invalidTimeoutRejected = false;
            try {
                Settings.from(invalid);
            } catch (IllegalArgumentException expected) {
                invalidTimeoutRejected = true;
            }

            System.out.println("charset=" + settings.charset.name());
            System.out.println("timeoutMillis=" +
                    client.connectTimeout().orElseThrow().toMillis());
            System.out.println("redirects=" + client.followRedirects());
            System.out.println("sha256Hello=" + sha256);
            System.out.println("base64RoundTrip=" + sample.equals(decoded));
            System.out.println("unknownImplKeyRejected=" +
                    unknownImplKeyRejected);
            System.out.println("invalidTimeoutRejected=" +
                    invalidTimeoutRejected);
            System.out.println("implementationClassPinned=false");
        } finally {
            Files.deleteIfExists(temporaryConfig);
        }
    }
}
```

### 7.2. Compile and stdout

```bash
javac -encoding UTF-8 --release 11 SupportedContractDemo.java
java SupportedContractDemo
```

**Actual stdout, compiled at Java 11 level and run on JDK 24:**

```text
charset=UTF-8
timeoutMillis=1500
redirects=NEVER
sha256Hello=2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824
base64RoundTrip=true
unknownImplKeyRejected=true
invalidTimeoutRejected=true
implementationClassPinned=false
```

### 7.3. Accurate interpretation

- `charset=UTF-8`: the app picks a standard charset instead of guessing the platform default.
- `timeoutMillis=1500`: public `HttpClient.connectTimeout` reflects the config; the client is created without sending a network request.
- `redirects=NEVER`: public enum holds the redirect policy.
- `sha256Hello=...`: deterministic SHA-256 digest of UTF-8 bytes `"hello"`; does not assert provider class names.
- `base64RoundTrip=true`: URL-safe Base64 encoder/decoder restores the input.
- `unknownImplKeyRejected=true`: the schema rejects the **simulated** `jdk.internal.http.impl` key, without claiming the JVM has this property.
- `invalidTimeoutRejected=true`: the demo's policy blocks timeout 0 outside 1–60,000 ms. This is an **application policy**, not a general contract for all Java timeouts.
- `implementationClassPinned=false`: an output line deliberately describing the demo's design; not an automated code scanner.

In the demo, `Properties.load(Reader)` is given a UTF-8 reader. `Properties.load(InputStream)` has different encoding semantics; do not treat the two overloads as identical for Unicode text. The config file here is a **temp file** created and deleted by the demo; never apply that deletion pattern to production config files.

### 7.4. Scope limitations

The demo does not test TLS/networking, does not handle config files with secrets, does not implement schema migration, does not test multiple JDK vendors, and does not prove security/compliance. Even when all output PASSes, you must still test the actual deployment environment.

## 8. Verifying APIs with Java 11 tools

### 8.1. Compiling with --release

```bash
javac -encoding UTF-8 --release 11 SupportedContractDemo.java
```

`--release 11` checks both the **source/target release and corresponding API surface**, preventing accidental use of post-Java 11 APIs. `-source 11 -target 11` alone is not equivalent because it does not constrain platform APIs to the target release.

`--release 11` does not guarantee non-JDK dependencies are runtime-compatible, providers are installed, or filesystem permissions are right. Runtime testing after compilation is still required.

### 8.2. Detecting JDK internal references

```bash
jdeps --jdk-internals my-application.jar
```

The command finds class-level dependencies on JDK internal APIs. For multi-release JARs `--multi-release 11` may be needed, paired with classpath/module path so the resolver locates dependencies.

In this lesson's testing:
- `jdeps --jdk-internals SupportedContractDemo.class` detected no JDK internal references in the **scanned main class**.
- `jdeps --list-deps SupportedContractDemo.class` listed the `java.base` and `java.net.http` modules.
- The classpath SPI test `jdeps --jdk-internals out` reported no internals.

These are **static analysis results within the given input scope**. They do not prove all string-based reflection, JNI/native code, runtime configs, or third-party libraries are clean.

### 8.3. Scanning deprecated Java SE APIs

```bash
jdeprscan --release 11 my-application.jar
```

`jdeprscan` identifies deprecated Java SE APIs in compiled classes/JARs. It is not a comprehensive internal-API scanner, nor does it check deprecations in third-party libraries. `@Deprecated` does not automatically mean removed or non-functional in the target release; read docs and check `forRemoval` when present.

Conversely, an internal API not marked deprecated can still be **unsupported** for applications.

### 8.4. CI and compatibility matrix

A solid pipeline includes:
1. Compiling for Java 11 using `--release 11` or the build tool equivalent.
2. Running `jdeps --jdk-internals` on the artifact and relevant dependencies.
3. Running `jdeprscan`/deprecation review, plus static scans for reflection/configs.
4. Positive/negative config schema tests.
5. Golden tests preserving wire formats/legacy data.
6. Runtime smoke/integration tests on target JDK 11 and supported modern JDKs across vendors/OSes/containers.
7. Security tests (providers, credentials, TLS) and load tests when changing timeouts/GC/network behavior.
8. Checking startup flags, module opens, support docs, changelogs, and rollback plans.

Do not claim "every vendor/OS is supported" without testing them. Define a **scoped compatibility matrix** and test within that scope.

## 9. Encapsulation and flags: temporarily crossing boundaries is not a contract

Since JDK 9, the module system enforces package exports/opens boundaries. Libraries reflecting into non-public JDK fields can break when upgrading JDKs. On JDK 17+, JEP 403 tightened default encapsulation for many JDK internals; unpermitted deep reflection can throw `InaccessibleObjectException`.

- `--add-exports` grants extra access to a package per export rules.
- `--add-opens` opens a package for deep reflective access to non-public members within the specified scope.
- They can be used **temporarily** for un-upgraded dependencies, yet do not turn an internal class into a public supported API.
- `--illegal-access` was a migration option for JDK 9–16; **it no longer works to permit internal access on JDK 17+**. Never recommend it as a current fix.

An illustrative anti-pattern:

```java
// ANTI-PATTERN — non-standalone snippet, deliberately not for production:
Field backing = String.class.getDeclaredField("value");
backing.setAccessible(true);
Object bytes = backing.get("sample");
```

Never depend on the private layout of `String`. Replace with the proper public operation: `getBytes(UTF_8)`, `toCharArray()`, `codePoints()`. When calling `String.length()`, remember it measures UTF-16 code units, not directly Unicode code points.

If a temporary flag is unavoidable:
- Name the dependency requiring it.
- Open only the exact needed package/consumer, never everything out of habit.
- Assign an owner/issue/deadline; test on the current JDK and next upgrade target.
- Plan to upgrade the library or eliminate the internal access.
- Never describe the flag as a long-term compatibility guarantee.

## 10. When vendor-specific config is a valid choice

Not every project needs to run on every Java distribution. Specialized needs exist such as GC tuning, HSM/FIPS providers, hardware-accelerated crypto, or vendor-documented JVM diagnostics.

In those cases:
1. Use only documented flags/APIs within the runtime support matrix.
2. Isolate vendor adapters or deployment profiles from business code.
3. Version-gate options and verify startup and effective settings.
4. Monitor CPU/latency/throughput/security rather than tuning blindly.
5. Keep a rollback path or alternate supported implementation.
6. Never drop security provider checks when compliance requires them.
7. Distinguish "supported in this JVM" from "Java SE standard".

**Portability is not rejecting every vendor feature; portability is transparency of contract and scope.**

## 11. Safe migration: preserve meaning, not just syntax

### 11.1. Find every place using legacy keys

Example of a **hypothetical config, not real APIs**:

```properties
http.implementationClass=jdk.internal.example.Client
http.timeout=1500
digest.provider=SUN
```

From this alone, you cannot tell whether `http.timeout` is connect or request timeout, ms or s, or whether pinning the provider reflects a security requirement.

Replacement direction:

```properties
http.connectTimeoutMillis=1500
http.redirects=NEVER
digest.algorithm=SHA-256
storage.charset=UTF-8
```

Before rolling out, answer:
- What behavior did the old config actually produce in the live environment?
- Does the new timeout alter scope or units?
- Do Base64 alphabet/padding or text encoding change persisted data/wire formats?
- Is provider pinning tied to FIPS/HSM?
- Do any consumers still read the old keys?
- Does the change require dual-read or a schema version?

### 11.2. Step-by-step process

1. Inventory applications, JARs, startup flags, and configs.
2. Identify the owner and real contract of each dependency.
3. Document expected behavior and negative cases.
4. Design the schema with validation/error policy.
5. Replace with public APIs/SPIs behind an adapter boundary.
6. Write data golden tests, API contract tests, and integration tests.
7. Run `jdeps` and target runtime checks, and scan reflection.
8. Roll out staged/canary while monitoring errors/latency.
9. Remove legacy keys/workaround flags once no consumers remain, with a clear rollback plan.

**Never** change code and delete old keys without testing if configurations are long-lived data or operational systems have not yet updated.

### 11.3. Fail-fast or fallback?

There is no single answer:
- **Secrets/crypto/TLS/certs/provider requirements:** usually prefer fail-closed when mandatory policy is unmet; never silently downgrade to weak algorithms.
- **Optional formatter/plugin:** can use a documented public fallback.
- **Timeouts:** never silently swap `1500ms` for a different timeout without warning/approval.
- **Unknown keys:** can reject to catch typos early, or log a migration warning per schema version; never forward raw unknown keys straight to an implementation.

## 12. Symptoms and fixes

| Symptom | Common cause | Action |
| --- | --- | --- |
| `InaccessibleObjectException` after JDK upgrade | Reflection into non-public JDK internals | Upgrade library or replace with public API; flags only temporary |
| `IllegalAccessError` | Package not exported | Remove internal dependency |
| `ClassNotFoundException` for impl name from config | Hardcoded implementation renamed/removed | Public interface/factory/SPI |
| `ServiceConfigurationError` | Invalid provider resource or missing dependency | Check `META-INF/services`/modules/constructor |
| Provider `SUN` does not exist | Vendor-pinned provider | JCA algorithm selection or proper compliance policy |
| `NoSuchAlgorithmException` | Algorithm unavailable | Use standard names, verify policy; avoid unsafe fallbacks |
| Corrupted Unicode after migration | Legacy encoding/default charset | Golden tests and schema-driven decode/migration |
| Timeout behavior changed even though API swap compiled | Wrong unit or connect vs request scope | Define and test exact deadline |
| `jdeps` clean yet runtime reflection fails | Dynamic config/reflective access | Review strings/flags/dependencies; runtime tests |
| `jdeprscan` clean yet internals remain | Tool serves a different goal | Combine with `jdeps --jdk-internals` |
| Java 11 runtime lacks API | Built on newer JDK without `--release` | Target build + real Java 11 run |
| Test fails only on provider/client class name | Asserting implementation details | Test behavior through public APIs |
| JVM flag no longer takes effect | Unsupported/removed/changed flag | Check vendor/JDK docs and staged rollout |

## 13. Architecture and CI review checklist

**Contract**
- [ ] Who owns the API/option and what is the version scope?
- [ ] Are there Javadocs/official docs or a support policy?
- [ ] Is this a Java SE API, documented JDK API, SPI, or vendor-specific option?
- [ ] Are data types, preconditions, exceptions, and behavior clearly stated?
- [ ] Are reflection into private JDK fields and imports of internal packages avoided?

**Configuration**
- [ ] Key names express intent without mentioning implementation classes.
- [ ] Explicit ms/bytes units, enums/charsets, and defaults.
- [ ] Parser validation with negative tests.
- [ ] Never log secrets/proxy credentials or raw configs.
- [ ] Schema migration plan and golden data tests exist.
- [ ] Vendor overrides have a compatibility matrix.

**Verification**
- [ ] `javac --release 11` passes.
- [ ] `jdeps --jdk-internals` runs across the entire artifact.
- [ ] `jdeprscan`/deprecation review performed.
- [ ] Dynamic reflection, dependency JARs, and native/config paths audited.
- [ ] Tests run on JDK 11 and supported runtimes.
- [ ] Wire formats, security providers, and HTTP behavior verified.
- [ ] Every temporary `--add-opens` has an owner/deadline.
- [ ] Rollback, monitoring, and operational guides documented.

## 14. Exercises with answers

**Q1.** Is a `public` Java class always a supported API?

**A:** No. Check module exports, documentation, and support contracts; a public internal class is not automatically an application API.

**Q2.** Why avoid `sun.misc.BASE64Encoder` in new Java 11 code?

**A:** It is an internal/legacy JDK dependency; use `java.util.Base64` with the right format.

**Q3.** Should `MessageDigest` be pinned to provider `SUN`?

**A:** Not by default. Use `getInstance("SHA-256")` when there are no compliance constraints; provider discovery belongs to the Java Security API.

**Q4.** Does `ServiceLoader` completely eliminate implementation names?

**A:** No: provider registration holds implementation names per the SPI packaging contract. Business code simply does not hardcode internal classes.

**Q5.** With multiple providers, does `findFirst()` select the right business strategy?

**A:** Not guaranteed. Define an explicit selection contract and avoid relying on iteration order.

**Q6.** Does `--add-opens` stabilize private JDK fields?

**A:** No. It only permits reflective access within the flag's scope; private layouts can still change.

**Q7.** Is `--illegal-access=permit` still a fix on JDK 17+?

**A:** No, this option no longer opens internals.

**Q8.** Does an empty `jdeps --jdk-internals` report prove zero use of internals?

**A:** No. Reflection/dynamic configs and unanalyzed libraries can be missed.

**Q9.** How does `jdeprscan` differ from `jdeps`?

**A:** `jdeprscan` locates deprecated Java SE APIs; `jdeps --jdk-internals` locates static JDK internal dependencies.

**Q10.** Why does `--release 11` matter?

**A:** It constrains source/target and the Java SE API surface to 11, preventing accidental use of APIs only available in newer JDKs.

**Q11.** What is missing from `http.timeout=1500`?

**A:** Units and scope (connect/request/overall); an explicit schema is needed.

**Q12.** Should the entire config be logged to debug provider errors?

**A:** No; configs can hold secrets, so log only safe keys/statuses.

**Q13.** Are `Properties.load(InputStream)` and a UTF-8 `Reader` identical?

**A:** No. Understand encoding contracts and use a charset-configured `Reader` when UTF-8 is needed.

**Q14.** Why should tests check `client.connectTimeout()` instead of `client.getClass().getName()`?

**A:** Timeout is part of the public contract; the concrete class name is an implementation detail.

**Q15.** Can you switch basic Base64 to unpadded URL-safe Base64 without migration testing?

**A:** No. Wire formats and persisted legacy data may differ.

**Q16.** Is the demo's SHA-256 suitable for storing passwords?

**A:** No. That is a verification digest; password storage requires dedicated password hashing and security policies.

**Q17.** When is a vendor-specific option valid?

**A:** When documented and tested on the specific JVM/version; isolate it inside a deployment profile.

**Q18.** Does passing a build on JDK 24 prove Java 11 compatibility?

**A:** No. You need `--release 11` and real Java 11 runtime tests, including dependencies.

**Q19.** If a library forces `--add-opens`, what should you do?

**A:** Identify the owner/dependency, upgrade or replace the library, and schedule flag removal; never treat it as a permanent fix.

**Q20.** What is the goal of "replacing implementation config with contracts"?

**A:** Decouple published needs and behavior from runtime internals, make configs verifiable, manage compatibility explicitly, and avoid breakage across JVM/provider changes.

## 15. Summary and official documentation

**Principles to remember:**
- Never equate "currently runs" with "supported long-term".
- Express behavior in app-owned configs with names, units, validation, and error policies.
- Use Java SE/public documented APIs and SPIs, never internal classes/fields.
- Do not pin providers or guess implementations by default, yet respect valid vendor/security requirements.
- `--add-opens`/`--add-exports` may serve as temporary workarounds; never turn internal APIs into public contracts.
- `javac --release 11`, `jdeps`, and `jdeprscan` are only part of verification; runtime/behavioral tests are mandatory.
- The Java 11 examples here were compiled, executed, and inspected for JDK internal dependencies.

**Applicable official sources:**
- [Oracle Java SE 11 — jdeps](https://docs.oracle.com/en/java/javase/11/tools/jdeps.html).
- [Oracle Java SE 11 — jdeprscan](https://docs.oracle.com/en/java/javase/11/tools/jdeprscan.html).
- [Oracle Java SE 11 — javac](https://docs.oracle.com/en/java/javase/11/tools/javac.html).
- [Oracle Java SE 11 — ServiceLoader](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/ServiceLoader.html).
- [Oracle Java SE 11 — MessageDigest](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/MessageDigest.html).
- [Oracle Java SE 11 — Java Cryptographic Service Providers](https://docs.oracle.com/en/java/javase/11/security/oracle-providers.html).
- [Oracle Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html).
- [Oracle Java SE 11 — StandardCharsets](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html).
- [Oracle Java SE 11 — Base64](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Base64.html).
- [Oracle Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Oracle Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).
- [Oracle Java SE 11 — Properties](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Properties.html).
- [Oracle Java SE 11 — Runtime.Version](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Runtime.Version.html).
- [Oracle Java SE 11 — Migration Guide](https://docs.oracle.com/en/java/javase/11/migrate/index.html).
- [Oracle JDK 17 — Strong Encapsulation and Migration](https://docs.oracle.com/en/java/javase/17/migrate/migrating-jdk-8-later-jdk-releases.html).
- [OpenJDK — JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403).
- [OpenJDK — JEP 261: Module System](https://openjdk.org/jeps/261).
